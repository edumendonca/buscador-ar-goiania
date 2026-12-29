"""Conectores para busca de catálogo e simulação real de frete para o CEP 74911-110."""

from __future__ import annotations

import json
import logging
import math
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import requests

from .classifier import classificar_produto, extrair_precos_vtex
from .config import (
    CEP_DESTINO,
    DATA_LIMITE_ENTREGA,
    FERIADOS_NACIONAIS,
    LEROY_MERLIN_PRODUCT_IDS,
    LojaConfig,
    TERMOS_BUSCA_DUFRIO,
    TERMOS_BUSCA_VTEX,
)

logger = logging.getLogger(__name__)
BRT = timezone(timedelta(hours=-3))

HEADERS_PADRAO = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8",
}


def _parse_prazo_dias(shipping_estimate: str) -> str:
    """Converte '8bd' / '3d' da VTEX para texto amigável em português."""
    if not shipping_estimate:
        return "A confirmar"
    m = re.match(r"(\d+)\s*(bd|d|h)", str(shipping_estimate).lower().strip())
    if not m:
        return str(shipping_estimate)
    qtd, unidade = int(m.group(1)), m.group(2)
    if unidade == "bd":
        return f"{qtd} dia útil" if qtd == 1 else f"{qtd} dias úteis"
    if unidade == "h":
        return f"{qtd} hora" if qtd == 1 else f"{qtd} horas"
    return f"{qtd} dia" if qtd == 1 else f"{qtd} dias"


def calcular_data_entrega(
    shipping_estimate: str,
    data_base: Optional[date] = None,
) -> Optional[date]:
    """
    Calcula a data estimada de entrega a partir do código VTEX ('8bd', '5d', '24h').
    Para dias úteis ('bd'), pula sábados, domingos e feriados nacionais configurados.
    """
    if not shipping_estimate:
        return None
    m = re.match(r"(\d+)\s*(bd|d|h)", str(shipping_estimate).lower().strip())
    if not m:
        return None

    hoje = data_base or datetime.now(BRT).date()
    qtd, unidade = int(m.group(1)), m.group(2)

    if unidade == "h":
        return hoje + timedelta(days=math.ceil(qtd / 24.0))
    if unidade == "d":
        return hoje + timedelta(days=qtd)

    # Dias úteis ('bd')
    atual = hoje
    restantes = qtd
    while restantes > 0:
        atual += timedelta(days=1)
        if atual.weekday() < 5 and atual not in FERIADOS_NACIONAIS:
            restantes -= 1
    return atual


def _eh_ponto_retirada_goiania(sla: Dict[str, Any]) -> bool:
    """Confirma se o ponto de retirada fica em Goiânia ou Aparecida de Goiânia."""
    nome = (sla.get("name") or "").lower()
    info = sla.get("pickupStoreInfo") or {}
    addr = info.get("address") or {}
    cidade = (addr.get("city") or "").lower()
    estado = (addr.get("state") or "").lower()
    friendly = (info.get("friendlyName") or "").lower()
    texto = f"{nome} {cidade} {friendly}"
    if estado == "go":
        return True
    return any(w in texto for w in ("goiania", "goiânia", "aparecida", "flamboyant", "matriz"))


def simular_frete_vtex(
    session: requests.Session,
    loja: LojaConfig,
    sku_id: str,
    seller_id: str,
    quantidade: int = 1,
    cep: str = CEP_DESTINO,
    data_limite: Optional[date] = DATA_LIMITE_ENTREGA,
) -> Optional[Dict[str, Any]]:
    """
    Simula frete real na API pública de checkout VTEX para o CEP informado.
    Aplica o prazo máximo obrigatório (ex.: até 15/01/2027) selecionando o frete
    mais barato que chega dentro da data limite.
    """
    url = f"{loja.base_url}/api/checkout/pub/orderForms/simulation"
    params = {"sc": loja.sales_channel} if loja.sales_channel else None
    payload = {
        "items": [
            {
                "id": str(sku_id),
                "quantity": int(quantidade),
                "seller": str(seller_id),
            }
        ],
        "postalCode": cep,
        "country": "BRA",
    }

    try:
        resp = session.post(url, params=params, json=payload, timeout=14)
        if resp.status_code >= 400 and params:
            # Algumas lojas rejeitam ?sc=1; tentar sem sales channel
            resp = session.post(url, json=payload, timeout=14)
        if resp.status_code >= 400:
            return None
        data = resp.json()
    except Exception as exc:
        logger.debug("Falha simulacao frete %s sku=%s: %s", loja.id, sku_id, exc)
        return None

    items_sim = data.get("items") or []
    if items_sim and items_sim[0].get("availability") not in (None, "available"):
        return {"disponivel_cep": False, "sim_data": data}

    logistics = data.get("logisticsInfo") or []
    slas = logistics[0].get("slas") or [] if logistics else []
    if not slas:
        return {"disponivel_cep": False, "sim_data": data}

    hoje_brt = datetime.now(BRT).date()
    aplicar_limite = data_limite is not None and hoje_brt <= data_limite

    def _filtrar_por_prazo(lista_slas: List[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], Optional[date]]]:
        validos: List[Tuple[Dict[str, Any], Optional[date]]] = []
        for s in lista_slas:
            dt = calcular_data_entrega(s.get("shippingEstimate", ""), data_base=hoje_brt)
            if aplicar_limite:
                if dt is None or dt > data_limite:
                    continue
            validos.append((s, dt))
        return validos

    entregas_validas = _filtrar_por_prazo(
        [s for s in slas if s.get("deliveryChannel") == "delivery"]
    )
    retiradas_validas = _filtrar_por_prazo(
        [
            s
            for s in slas
            if s.get("deliveryChannel") == "pickup-in-point" and _eh_ponto_retirada_goiania(s)
        ]
    )

    melhor_entrega, data_entrega = (
        min(entregas_validas, key=lambda pair: pair[0].get("price", 10**9))
        if entregas_validas
        else (None, None)
    )
    melhor_retirada, data_retirada = (
        min(retiradas_validas, key=lambda pair: pair[0].get("price", 10**9))
        if retiradas_validas
        else (None, None)
    )

    if not melhor_entrega and not melhor_retirada:
        return {"disponivel_cep": False, "motivo_bloqueio": "prazo_excedido", "sim_data": data}

    frete_entrega = round(melhor_entrega["price"] / 100.0, 2) if melhor_entrega else None
    prazo_entrega = _parse_prazo_dias(melhor_entrega.get("shippingEstimate", "")) if melhor_entrega else None

    retirada_info = None
    if melhor_retirada:
        pinfo = melhor_retirada.get("pickupStoreInfo") or {}
        retirada_info = {
            "disponivel": True,
            "nome_loja": pinfo.get("friendlyName") or melhor_retirada.get("name") or loja.nome,
            "preco": round(melhor_retirada.get("price", 0) / 100.0, 2),
            "prazo": _parse_prazo_dias(melhor_retirada.get("shippingEstimate", "")),
            "data_estimada_iso": data_retirada.isoformat() if data_retirada else None,
            "data_estimada_br": data_retirada.strftime("%d/%m/%Y") if data_retirada else None,
        }

    # Menor custo logístico considerando entrega no CEP (ou retirada gratuita em Goiânia se só retirada atender o prazo)
    frete_efetivo = frete_entrega if frete_entrega is not None else retirada_info["preco"]
    modo_frete = "entrega" if frete_entrega is not None else "retirada_goiania"
    data_efetiva = data_entrega if data_entrega is not None else data_retirada

    return {
        "disponivel_cep": True,
        "frete_entrega": frete_entrega,
        "prazo_entrega": prazo_entrega,
        "data_entrega_iso": data_efetiva.isoformat() if data_efetiva else None,
        "data_entrega_br": data_efetiva.strftime("%d/%m/%Y") if data_efetiva else None,
        "retirada_goiania": retirada_info,
        "frete_efetivo": frete_efetivo,
        "modo_frete": modo_frete,
        "sim_data": data,
    }


def _selecionar_melhor_seller(item: Dict[str, Any]) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """Escolhe o seller disponível com menor preço para um SKU."""
    melhor = None
    menor_preco = float("inf")
    for seller in item.get("sellers") or []:
        co = seller.get("commertialOffer") or {}
        if not co.get("IsAvailable"):
            continue
        if int(co.get("AvailableQuantity") or 0) <= 0:
            continue
        preco = float(co.get("Price") or 0.0)
        if preco > 0 and preco < menor_preco:
            menor_preco = preco
            melhor = (seller, co)
    return melhor


def _montar_link_produto(loja: LojaConfig, produto: Dict[str, Any]) -> str:
    """Garante URL completa e válida para comprar o produto."""
    link = produto.get("link") or ""
    if link.startswith("http"):
        return link
    link_text = produto.get("linkText") or ""
    if link_text:
        return f"{loja.base_url.rstrip('/')}/{link_text.lstrip('/')}/p"
    return loja.base_url


def coletar_loja_vtex(loja: LojaConfig) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Busca todos os produtos relevantes em uma loja VTEX, filtra pelos critérios do usuário
    e simula o frete real para o CEP 74911-110 nos candidatos classificados.
    """
    session = requests.Session()
    session.headers.update(HEADERS_PADRAO)

    termos = list(TERMOS_BUSCA_VTEX) + list(loja.termos_extras)
    produtos_brutos: Dict[str, Dict[str, Any]] = {}
    erros_busca = 0

    # 1. Varredura completa de categorias configuradas (especialmente lojas físicas em Goiânia)
    for cat_path in loja.category_paths:
        for inicio in (0, 50, 100):
            url = f"{loja.base_url}/api/catalog_system/pub/products/search/{cat_path}"
            try:
                resp = session.get(url, params={"_from": inicio, "_to": inicio + 49}, timeout=12)
                if resp.status_code not in (200, 206):
                    break
                lista = resp.json()
                if not isinstance(lista, list) or not lista:
                    break
                for prod in lista:
                    pid = str(prod.get("productId") or prod.get("linkText") or "")
                    if pid and pid not in produtos_brutos:
                        produtos_brutos[pid] = prod
                if len(lista) < 50:
                    break
            except Exception as exc:
                erros_busca += 1
                logger.debug("Erro categoria %s path=%s: %s", loja.id, cat_path, exc)
                break

    # 2. Buscas por termos estratégicos (marcas, BTUs, Wi-Fi e Cassete 1 Via)
    for termo in termos:
        url = f"{loja.base_url}/api/catalog_system/pub/products/search/{quote(termo)}"
        try:
            resp = session.get(url, params={"_from": 0, "_to": 35}, timeout=12)
            if resp.status_code not in (200, 206):
                continue
            lista = resp.json()
            if not isinstance(lista, list):
                continue
            for prod in lista:
                pid = str(prod.get("productId") or prod.get("linkText") or "")
                if pid and pid not in produtos_brutos:
                    produtos_brutos[pid] = prod
        except Exception as exc:
            erros_busca += 1
            logger.debug("Erro busca %s termo=%s: %s", loja.id, termo, exc)

    # Classificar e pré-filtrar produtos elegíveis antes de simular frete
    candidatos: List[Dict[str, Any]] = []
    for prod in produtos_brutos.values():
        items = prod.get("items") or []
        for item in items:
            escolha = _selecionar_melhor_seller(item)
            if not escolha:
                continue
            seller, co = escolha
            sku_name = item.get("nameComplete") or item.get("name") or ""
            meta = classificar_produto(prod, sku_name=sku_name)
            if not meta:
                continue

            precos_prelim = extrair_precos_vtex(co)
            if not precos_prelim:
                continue
            if precos_prelim["preco_pix"] < meta["preco_minimo_sanidade"]:
                continue

            imagens = item.get("images") or []
            imagem_url = imagens[0].get("imageUrl", "") if imagens else ""

            seller_id_str = str(seller.get("sellerId") or "1")
            seller_nome = (seller.get("sellerName") or loja.nome).strip()

            # Se a loja física de Goiânia está vendendo via seller terceiro (marketplace), marcar como online
            eh_seller_proprio = (
                seller_id_str == "1"
                or loja.nome.lower() in seller_nome.lower()
                or loja.id in seller_nome.lower()
            )
            tipo_efetivo = loja.tipo if eh_seller_proprio else "online"
            loja_exibicao = (
                loja.nome if eh_seller_proprio else f"{loja.nome} (via {seller_nome})"
            )
            cidade_efetiva = (
                loja.cidade_loja if eh_seller_proprio else f"Marketplace {loja.nome}"
            )

            candidatos.append(
                {
                    "loja_id": loja.id,
                    "loja_nome": loja_exibicao,
                    "loja_base_nome": loja.nome,
                    "loja_tipo": tipo_efetivo,
                    "loja_cidade": cidade_efetiva,
                    "produto_id": str(prod.get("productId") or ""),
                    "sku_id": str(item.get("itemId") or ""),
                    "seller_id": seller_id_str,
                    "seller_nome": seller_nome,
                    "titulo": (prod.get("productName") or sku_name).strip(),
                    "modelo_ref": prod.get("productReference") or "",
                    "link": _montar_link_produto(loja, prod),
                    "imagem": imagem_url,
                    "co": co,
                    **meta,
                }
            )
            # 1 SKU disponível por produto (evita duplicatas de cor/embalagem)
            break

    # Simular frete real CEP 74911-110 em paralelo para os candidatos da loja
    ofertas_finais: List[Dict[str, Any]] = []

    def _processar_candidato(cand: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        sim = simular_frete_vtex(
            session=session,
            loja=loja,
            sku_id=cand["sku_id"],
            seller_id=cand["seller_id"],
            quantidade=1,
        )
        if not sim or not sim.get("disponivel_cep"):
            return None

        precos = extrair_precos_vtex(cand["co"], sim_data=sim.get("sim_data"))
        if not precos or precos["preco_pix"] < cand["preco_minimo_sanidade"]:
            return None

        frete_1x = sim["frete_efetivo"]
        retirada = sim.get("retirada_goiania")

        # Para Splits (usuário quer 2x 9k e 2x 12k), simular também frete de 2 unidades juntas!
        frete_2x = None
        if cand["categoria"] in ("split_9k", "split_12k"):
            sim2 = simular_frete_vtex(
                session=session,
                loja=loja,
                sku_id=cand["sku_id"],
                seller_id=cand["seller_id"],
                quantidade=2,
            )
            if sim2 and sim2.get("disponivel_cep"):
                frete_2x = sim2["frete_efetivo"]

        total_pix_1x = round(precos["preco_pix"] + frete_1x, 2)
        total_parcelado_1x = round(precos["preco_parcelado"] + frete_1x, 2)

        # Se tiver retirada gratuita em Goiânia, calcular também total retirando na loja
        total_pix_retirada = (
            round(precos["preco_pix"] + retirada["preco"], 2) if retirada else None
        )

        # Limpar objeto bruto VTEX antes de retornar
        oferta = {k: v for k, v in cand.items() if k not in ("co", "preco_minimo_sanidade")}
        oferta.update(
            {
                **precos,
                "frete_entrega": sim.get("frete_entrega"),
                "prazo_entrega": sim.get("prazo_entrega"),
                "data_entrega_iso": sim.get("data_entrega_iso"),
                "data_entrega_br": sim.get("data_entrega_br"),
                "frete_1x": frete_1x,
                "frete_2x": frete_2x,
                "modo_frete": sim.get("modo_frete"),
                "retirada_goiania": retirada,
                "total_pix_com_frete": total_pix_1x,
                "total_parcelado_com_frete": total_parcelado_1x,
                "total_pix_retirada": total_pix_retirada,
                "total_2x_pix_com_frete": (
                    round(precos["preco_pix"] * 2 + frete_2x, 2)
                    if frete_2x is not None
                    else round(total_pix_1x * 2, 2)
                ),
            }
        )
        return oferta

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(_processar_candidato, c) for c in candidatos]
        for fut in as_completed(futures):
            try:
                res = fut.result()
                if res:
                    ofertas_finais.append(res)
            except Exception as exc:
                logger.debug("Erro processando candidato %s: %s", loja.id, exc)

    resumo_loja = {
        "loja_id": loja.id,
        "loja_nome": loja.nome,
        "loja_tipo": loja.tipo,
        "cidade": loja.cidade_loja,
        "observacao": loja.observacao,
        "url": loja.base_url,
        "produtos_varridos": len(produtos_brutos),
        "candidatos_elegiveis": len(candidatos),
        "ofertas_com_frete_cep": len(ofertas_finais),
        "status": "ok" if produtos_brutos or erros_busca == 0 else "erro",
    }
    return ofertas_finais, resumo_loja


def _prazo_texto_para_codigo(texto_prazo: str) -> str:
    """Converte texto em português ('8 dias úteis', '3 dias') para código ('8bd', '3d')."""
    if not texto_prazo:
        return ""
    t = str(texto_prazo).lower().strip()
    m = re.search(r"(\d+)\s*dia", t)
    if not m:
        return ""
    qtd = m.group(1)
    if "util" in t or "útil" in t or "uteis" in t or "úteis" in t:
        return f"{qtd}bd"
    return f"{qtd}d"


def _simular_frete_dufrio(
    session: requests.Session,
    produto_id: int,
    quantidade: int = 1,
    cep: str = CEP_DESTINO,
    data_limite: Optional[date] = DATA_LIMITE_ENTREGA,
) -> Optional[Dict[str, Any]]:
    """Simula frete e prazo reais na API Wap.store da Dufrio para o CEP informado."""
    url = "https://www.dufrio.com.br/api/v2/front/shipment/product"
    payload = {
        "idProduto": int(produto_id),
        "idAtributoValor": 0,
        "cep": cep,
        "quantidade": int(quantidade),
    }
    try:
        resp = session.post(url, json=payload, timeout=12)
        if resp.status_code >= 400:
            return None
        data = resp.json()
    except Exception as exc:
        logger.debug("Erro frete Dufrio id=%s: %s", produto_id, exc)
        return None

    fretes = data.get("fretes") or []
    if not fretes:
        return {"disponivel_cep": False}

    hoje_brt = datetime.now(BRT).date()
    aplicar_limite = data_limite is not None and hoje_brt <= data_limite

    entregas_validas = []
    retiradas_validas = []
    for f in fretes:
        cod_prazo = _prazo_texto_para_codigo(f.get("prazo") or "")
        dt = calcular_data_entrega(cod_prazo, data_base=hoje_brt) if cod_prazo else None
        if aplicar_limite and (dt is None or dt > data_limite):
            continue
        tipo_f = (f.get("tipo") or "").lower()
        label_f = (f.get("label") or "").lower()
        if "retir" in tipo_f or "retir" in label_f:
            if any(w in label_f for w in ("goiania", "goiânia", "aparecida")):
                retiradas_validas.append((f, dt))
        else:
            entregas_validas.append((f, dt))

    melhor_entrega, data_entrega = (
        min(entregas_validas, key=lambda x: float(x[0].get("valor", 10**9)))
        if entregas_validas
        else (None, None)
    )
    melhor_retirada, data_retirada = (
        min(retiradas_validas, key=lambda x: float(x[0].get("valor", 10**9)))
        if retiradas_validas
        else (None, None)
    )

    if not melhor_entrega and not melhor_retirada:
        return {"disponivel_cep": False, "motivo_bloqueio": "prazo_excedido"}

    frete_entrega = round(float(melhor_entrega.get("valor", 0.0)), 2) if melhor_entrega else None
    prazo_entrega = melhor_entrega.get("prazo") if melhor_entrega else None

    retirada_info = None
    if melhor_retirada:
        retirada_info = {
            "disponivel": True,
            "nome_loja": melhor_retirada.get("label") or "Dufrio Goiânia",
            "preco": round(float(melhor_retirada.get("valor", 0.0)), 2),
            "prazo": melhor_retirada.get("prazo") or "A confirmar",
            "data_estimada_iso": data_retirada.isoformat() if data_retirada else None,
            "data_estimada_br": data_retirada.strftime("%d/%m/%Y") if data_retirada else None,
        }

    frete_efetivo = frete_entrega if frete_entrega is not None else retirada_info["preco"]
    data_efetiva = data_entrega if data_entrega is not None else data_retirada

    return {
        "disponivel_cep": True,
        "frete_entrega": frete_entrega,
        "prazo_entrega": prazo_entrega,
        "data_entrega_iso": data_efetiva.isoformat() if data_efetiva else None,
        "data_entrega_br": data_efetiva.strftime("%d/%m/%Y") if data_efetiva else None,
        "retirada_goiania": retirada_info,
        "frete_efetivo": frete_efetivo,
        "modo_frete": "entrega" if frete_entrega is not None else "retirada_goiania",
    }


def coletar_loja_dufrio(loja: LojaConfig) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Coleta catálogo, ficha técnica e frete real CEP 74911-110 na API Wap.store da Dufrio."""
    session = requests.Session()
    session.headers.update({**HEADERS_PADRAO, "app-token": "wapstore"})

    produtos_brutos: Dict[str, Dict[str, Any]] = {}
    erros = 0

    # 1. Listagem de categorias principais (Split Inverter e Cassete)
    for cat_url in ("/ar-condicionado/ar-condicionado-split-cassete", "/ar-condicionado/ar-condicionado-split-inverter"):
        for offset in (0, 48):
            try:
                r = session.get(
                    f"{loja.base_url}/api/v2/front/url/product/listing/category",
                    params={"url": cat_url, "offset": offset, "limit": 48},
                    timeout=12,
                )
                if r.status_code != 200:
                    break
                lista = (r.json().get("conteudo") or {}).get("produtos") or []
                for p in lista:
                    pid = str(p.get("id") or "")
                    if pid and pid not in produtos_brutos:
                        produtos_brutos[pid] = p
                if len(lista) < 48:
                    break
            except Exception as exc:
                erros += 1
                logger.debug("Erro cat Dufrio %s: %s", cat_url, exc)
                break

    # 2. Buscas direcionadas por termos
    for termo in TERMOS_BUSCA_DUFRIO:
        try:
            r = session.get(
                f"{loja.base_url}/api/v2/front/url/product/listing/search",
                params={"busca": termo, "offset": 0, "limit": 36},
                timeout=12,
            )
            if r.status_code != 200:
                continue
            lista = (r.json().get("conteudo") or {}).get("produtos") or []
            for p in lista:
                pid = str(p.get("id") or "")
                if pid and pid not in produtos_brutos:
                    produtos_brutos[pid] = p
        except Exception as exc:
            erros += 1
            logger.debug("Erro busca Dufrio %s: %s", termo, exc)

    # Pré-filtrar produtos em estoque e elegíveis
    candidatos: List[Dict[str, Any]] = []
    for p in produtos_brutos.values():
        if not p.get("estoque") or int(p.get("estoque") or 0) <= 0:
            # Em alguns retornos de listagem estoque pode ser boolean ou int > 0
            if p.get("status") != "disponivel" and not p.get("precos", {}).get("por"):
                continue
        precos_raw = p.get("precos") or {}
        preco_por = float(precos_raw.get("por") or 0.0)
        preco_vista = float(precos_raw.get("vista") or preco_por)
        if preco_vista <= 0:
            continue

        marca_raw = (p.get("marca") or {}).get("nome") or ""
        titulo = (p.get("nome") or "").strip()

        # Montar dict compatível com classificar_produto
        prod_norm: Dict[str, Any] = {
            "productName": titulo,
            "brand": marca_raw,
            "description": "",
        }
        # Se for potencial candidato das marcas permitidas, buscar detalhe para specs/dimensões exatas
        if not any(m in f"{marca_raw} {titulo}".lower() for m in ("gree", "lg", "midea", "samsung", "carrier")):
            continue

        # Pré-classificação rápida antes de buscar detalhe
        meta = classificar_produto(prod_norm)
        if not meta:
            # Buscar detalhe apenas se puder ser Split 9k/12k ou Cassete 1 Via que omitiu Wi-Fi/Classe A no título
            if not any(b in titulo for b in ("9000", "9.000", "12000", "12.000", "18000", "18.000", "22000", "22.000", "24000", "24.000")):
                continue

        candidatos.append(
            {
                "raw": p,
                "prod_norm": prod_norm,
                "preco_por": preco_por,
                "preco_vista": preco_vista,
                "preco_de": float(precos_raw.get("de") or preco_por),
                "parcelamento": precos_raw.get("parcelamento") or [],
            }
        )

    ofertas_finais: List[Dict[str, Any]] = []

    def _processar_dufrio(item_cand: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        p = item_cand["raw"]
        prod_norm = dict(item_cand["prod_norm"])
        url_full = p.get("url") or ""
        path_rel = url_full.replace(loja.base_url, "") if url_full.startswith(loja.base_url) else url_full

        # Buscar detalhe para ficha técnica (Wi-Fi, Procel A, dimensões do Cassete)
        if path_rel:
            try:
                rd = session.get(
                    f"{loja.base_url}/api/v2/front/url/product/detail",
                    params={"url": path_rel},
                    timeout=10,
                )
                if rd.status_code == 200:
                    cont = rd.json().get("conteudo") or {}
                    if cont.get("estoque") == 0 and not cont.get("estoqueArmazem"):
                        return None
                    for grupo in cont.get("caracteristicas") or cont.get("atributos") or []:
                        for it in grupo.get("itens") or []:
                            lbl = it.get("label")
                            val = it.get("valor")
                            if lbl and val:
                                prod_norm[str(lbl)] = [str(val)]
                    descs = cont.get("descricoes") or {}
                    if isinstance(descs, dict):
                        prod_norm["description"] = " ".join(str(v) for v in descs.values() if v)
            except Exception:
                pass

        meta = classificar_produto(prod_norm)
        if not meta:
            return None

        preco_pix = round(item_cand["preco_vista"], 2)
        if preco_pix < meta["preco_minimo_sanidade"]:
            return None

        # Simular frete real CEP 74911-110 (com limite até 15/01/2027)
        sim = _simular_frete_dufrio(session, p["id"], quantidade=1)
        if not sim or not sim.get("disponivel_cep"):
            return None

        frete_1x = sim["frete_efetivo"]
        frete_2x = None
        if meta["categoria"] in ("split_9k", "split_12k"):
            sim2 = _simular_frete_dufrio(session, p["id"], quantidade=2)
            if sim2 and sim2.get("disponivel_cep"):
                frete_2x = sim2["frete_efetivo"]

        # Melhor parcelamento sem juros (taxa <= 0)
        sem_juros = [
            x
            for x in item_cand["parcelamento"]
            if float(x.get("taxa", 1)) <= 0 and int(x.get("parcelas", 0)) >= 1
        ]
        if sem_juros:
            melhor_p = max(sem_juros, key=lambda x: int(x.get("parcelas", 0)))
            max_parc = int(melhor_p["parcelas"])
            val_parc = round(float(melhor_p["valorParcela"]), 2)
            preco_parc = round(float(melhor_p["valorTotal"]), 2)
        else:
            max_parc = 1
            val_parc = round(item_cand["preco_por"], 2)
            preco_parc = round(item_cand["preco_por"], 2)

        desc_pct = (
            round((1.0 - preco_pix / preco_parc) * 100.0, 1)
            if preco_parc > 0 and preco_pix < preco_parc
            else 0.0
        )

        # Extrair imagem
        midias = p.get("midias") or {}
        imagens = midias.get("imagens") or p.get("imagens") or []
        img_url = ""
        if isinstance(imagens, list) and imagens:
            img0 = imagens[0]
            img_url = img0.get("arquivos", {}).get("media") or img0.get("url") or img0.get("src") or "" if isinstance(img0, dict) else str(img0)

        retirada = sim.get("retirada_goiania")
        total_pix_1x = round(preco_pix + frete_1x, 2)
        total_parc_1x = round(preco_parc + frete_1x, 2)

        oferta = {k: v for k, v in meta.items() if k != "preco_minimo_sanidade"}
        oferta.update(
            {
                "loja_id": loja.id,
                "loja_nome": loja.nome,
                "loja_base_nome": loja.nome,
                "loja_tipo": loja.tipo,
                "loja_cidade": loja.cidade_loja,
                "produto_id": str(p.get("id")),
                "sku_id": str(p.get("sku") or p.get("id")),
                "seller_id": "1",
                "seller_nome": loja.nome,
                "titulo": (p.get("nome") or "").strip(),
                "modelo_ref": str(p.get("mpn") or p.get("sku") or ""),
                "link": url_full if url_full.startswith("http") else f"{loja.base_url}{url_full}",
                "imagem": img_url,
                "preco_pix": preco_pix,
                "preco_parcelado": preco_parc,
                "preco_lista": round(item_cand["preco_de"], 2),
                "max_parcelas_sem_juros": max_parc,
                "valor_parcela_sem_juros": val_parc,
                "desconto_pix_pct": desc_pct,
                "frete_entrega": sim.get("frete_entrega"),
                "prazo_entrega": sim.get("prazo_entrega"),
                "data_entrega_iso": sim.get("data_entrega_iso"),
                "data_entrega_br": sim.get("data_entrega_br"),
                "frete_1x": frete_1x,
                "frete_2x": frete_2x,
                "modo_frete": sim.get("modo_frete"),
                "retirada_goiania": retirada,
                "total_pix_com_frete": total_pix_1x,
                "total_parcelado_com_frete": total_parc_1x,
                "total_pix_retirada": round(preco_pix + retirada["preco"], 2) if retirada else None,
                "total_2x_pix_com_frete": (
                    round(preco_pix * 2 + frete_2x, 2)
                    if frete_2x is not None
                    else round(total_pix_1x * 2, 2)
                ),
            }
        )
        return oferta

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_processar_dufrio, c) for c in candidatos]
        for fut in as_completed(futs):
            try:
                res = fut.result()
                if res:
                    ofertas_finais.append(res)
            except Exception as exc:
                logger.debug("Erro processando Dufrio: %s", exc)

    resumo = {
        "loja_id": loja.id,
        "loja_nome": loja.nome,
        "loja_tipo": loja.tipo,
        "cidade": loja.cidade_loja,
        "observacao": loja.observacao,
        "url": loja.base_url,
        "produtos_varridos": len(produtos_brutos),
        "candidatos_elegiveis": len(candidatos),
        "ofertas_com_frete_cep": len(ofertas_finais),
        "status": "ok" if produtos_brutos or erros == 0 else "erro",
    }
    return ofertas_finais, resumo


def coletar_loja_leroy(loja: LojaConfig) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Coleta preços e disponibilidade na região Goiânia (X-Region: goiania) via API /api/v3/
    da Leroy Merlin, identificando Clique e Retire gratuito na loja de Goiânia (Av. Goiás Norte).
    """
    session = requests.Session()
    session.headers.update({**HEADERS_PADRAO, "X-Region": "goiania"})

    ofertas_finais: List[Dict[str, Any]] = []
    varridos = 0
    elegiveis = 0
    hoje_brt = datetime.now(BRT).date()

    def _processar_lm(pid: int) -> Optional[Dict[str, Any]]:
        nonlocal varridos, elegiveis
        try:
            rp = session.get(f"{loja.base_url}/api/v3/products/{pid}", timeout=10)
            if rp.status_code != 200:
                return None
            varridos += 1
            prod = (rp.json().get("data") or {}).get("product") or {}
            if not prod.get("isAvailableOnEcommerce"):
                return None

            rs = session.get(f"{loja.base_url}/api/v3/products/{pid}/sellers", timeout=10)
            if rs.status_code != 200:
                return None
            sellers = rs.json().get("data") or []
            if not sellers:
                return None

            # Converter characteristics da Leroy para formato VTEX usado por classificar_produto
            prod_norm: Dict[str, Any] = {
                "productName": prod.get("name") or "",
                "brand": prod.get("brand") or "",
                "description": prod.get("description") or prod.get("fullDescription") or "",
            }
            for ch in prod.get("characteristics") or []:
                cname = ch.get("name")
                cval = ch.get("value")
                if cname and cval:
                    prod_norm[str(cname)] = [str(cval)]

            meta = classificar_produto(prod_norm)
            if not meta:
                return None
            elegiveis += 1

            # Escolher melhor seller disponível (priorizando menor preço à vista)
            melhor_sel = None
            menor_pix = float("inf")
            for sel in sellers:
                scopes = sel.get("ecommerceScopes") or {}
                if not scopes.get("canPurchase"):
                    continue
                pr = sel.get("pricing") or {}
                to_val = (pr.get("price") or {}).get("to")
                if to_val is None:
                    continue
                pix_val = float(to_val)
                if pix_val >= meta["preco_minimo_sanidade"] and pix_val < menor_pix:
                    menor_pix = pix_val
                    melhor_sel = sel

            if not melhor_sel:
                return None

            pr = melhor_sel.get("pricing") or {}
            inst = pr.get("installment") or {}
            preco_pix = round(float((pr.get("price") or {}).get("to")), 2)
            preco_parc = round(float(inst.get("totalValue") or (pr.get("price") or {}).get("from") or preco_pix), 2)
            max_parc = int(inst.get("quantity") or 1)
            val_parc = round(float(inst.get("value") or (preco_parc / max(max_parc, 1))), 2)
            desc_pct = (
                round((1.0 - preco_pix / preco_parc) * 100.0, 1)
                if preco_parc > 0 and preco_pix < preco_parc
                else 0.0
            )

            shop = melhor_sel.get("shop") or {}
            shop_id = str(shop.get("id") or "")
            shop_nome = (shop.get("name") or loja.nome).strip()
            eh_1p = shop_id == "leroy" or "leroy" in shop_nome.lower()
            can_pickup = bool((melhor_sel.get("ecommerceScopes") or {}).get("canPickupInStore"))
            is_free_ship = bool(melhor_sel.get("isFreeShipping"))

            retirada = None
            frete_1x = 0.0
            frete_a_confirmar = False
            prazo_txt = "Consultar no site"
            data_ent_iso = None
            data_ent_br = None

            if can_pickup:
                dt_ret = calcular_data_entrega("1bd", data_base=hoje_brt)
                retirada = {
                    "disponivel": True,
                    "nome_loja": "Leroy Merlin Goiânia (Av. Goiás Norte)",
                    "preco": 0.0,
                    "prazo": "Clique e Retire (1 dia útil)",
                    "data_estimada_iso": dt_ret.isoformat() if dt_ret else None,
                    "data_estimada_br": dt_ret.strftime("%d/%m/%Y") if dt_ret else None,
                }
                prazo_txt = "Retira em Goiânia (1 dia útil)"
                data_ent_iso = dt_ret.isoformat() if dt_ret else None
                data_ent_br = dt_ret.strftime("%d/%m/%Y") if dt_ret else None
            elif is_free_ship:
                prazo_txt = "Frete Grátis (confirmar prazo no site)"
                frete_a_confirmar = False
            else:
                # API pública /api/v3/ da Leroy não retorna cotação de frete sem carrinho:
                # sinalizar explicitamente no painel para o usuário conferir frete/prazo no site.
                frete_a_confirmar = True
                prazo_txt = "Frete/prazo a confirmar no site"

            medias = prod.get("medias") or prod.get("visualMedias") or []
            img_url = ""
            if isinstance(medias, list) and medias:
                m0 = medias[0]
                img_url = m0.get("url") or m0.get("src") or "" if isinstance(m0, dict) else str(m0)

            tipo_efetivo = "fisica_goiania" if (eh_1p or can_pickup) else "online"
            loja_exib = "Leroy Merlin" if eh_1p else f"Leroy Merlin (via {shop_nome})"
            cidade_exib = "Goiânia - GO (Av. Goiás Norte)" if (eh_1p or can_pickup) else "Marketplace Leroy Merlin"

            oferta = {k: v for k, v in meta.items() if k != "preco_minimo_sanidade"}
            oferta.update(
                {
                    "loja_id": loja.id,
                    "loja_nome": loja_exib,
                    "loja_base_nome": loja.nome,
                    "loja_tipo": tipo_efetivo,
                    "loja_cidade": cidade_exib,
                    "produto_id": str(pid),
                    "sku_id": str(pid),
                    "seller_id": shop_id or "leroy",
                    "seller_nome": shop_nome,
                    "titulo": (prod.get("name") or "").strip(),
                    "modelo_ref": str(prod.get("publicId") or pid),
                    "link": prod.get("url") or f"{loja.base_url}/p/{pid}",
                    "imagem": img_url,
                    "preco_pix": preco_pix,
                    "preco_parcelado": preco_parc,
                    "preco_lista": preco_parc,
                    "max_parcelas_sem_juros": max_parc,
                    "valor_parcela_sem_juros": val_parc,
                    "desconto_pix_pct": desc_pct,
                    "frete_entrega": None if frete_a_confirmar else 0.0,
                    "prazo_entrega": prazo_txt,
                    "data_entrega_iso": data_ent_iso,
                    "data_entrega_br": data_ent_br,
                    "frete_1x": frete_1x,
                    "frete_2x": 0.0 if not frete_a_confirmar else None,
                    "frete_a_confirmar": frete_a_confirmar,
                    "modo_frete": "retirada_goiania" if can_pickup else ("entrega" if is_free_ship else "confirmar_site"),
                    "retirada_goiania": retirada,
                    "total_pix_com_frete": preco_pix,
                    "total_parcelado_com_frete": preco_parc,
                    "total_pix_retirada": preco_pix if retirada else None,
                    "total_2x_pix_com_frete": round(preco_pix * 2, 2),
                }
            )
            return oferta
        except Exception as exc:
            logger.debug("Erro Leroy Merlin pid=%s: %s", pid, exc)
            return None

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_processar_lm, pid) for pid in LEROY_MERLIN_PRODUCT_IDS]
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                ofertas_finais.append(res)

    resumo = {
        "loja_id": loja.id,
        "loja_nome": loja.nome,
        "loja_tipo": loja.tipo,
        "cidade": loja.cidade_loja,
        "observacao": loja.observacao,
        "url": loja.base_url,
        "produtos_varridos": varridos,
        "candidatos_elegiveis": elegiveis,
        "ofertas_com_frete_cep": len(ofertas_finais),
        "status": "ok" if varridos > 0 else "erro",
    }
    return ofertas_finais, resumo


def _simular_frete_bomar(
    session: requests.Session,
    loja: LojaConfig,
    product_id: str,
    sku: str,
    preco_unit: float,
    quantidade: int = 1,
    cep: str = CEP_DESTINO,
    data_limite: Optional[date] = DATA_LIMITE_ENTREGA,
) -> Optional[Dict[str, Any]]:
    """Simula frete e prazo reais na API CloudCommerce da Bom Ar Condicionado (Goiânia)."""
    url = f"{loja.base_url}/_api/modules/calculate_shipping"
    payload = {
        "to": {"zip": cep},
        "items": [
            {
                "product_id": product_id,
                "sku": str(sku),
                "quantity": int(quantidade),
                "price": float(preco_unit),
                "final_price": float(preco_unit),
            }
        ],
    }
    try:
        resp = session.post(url, json=payload, timeout=12)
        if resp.status_code != 200:
            return None
        data = resp.json()
    except Exception as exc:
        logger.debug("Erro frete Bom Ar sku=%s: %s", sku, exc)
        return None

    hoje_brt = datetime.now(BRT).date()
    aplicar_limite = data_limite is not None and hoje_brt <= data_limite

    servicos_validos = []
    for bloco in data.get("result") or []:
        svcs = (bloco.get("response") or {}).get("shipping_services") or []
        for sv in svcs:
            line = sv.get("shipping_line") or {}
            dt_info = line.get("delivery_time") or {}
            post_info = line.get("posting_deadline") or {}
            dias = int(dt_info.get("days") or 0) + int(post_info.get("days") or 0)
            working = bool(dt_info.get("working_days", True))
            cod = f"{max(dias, 1)}bd" if working else f"{max(dias, 1)}d"
            dt_est = calcular_data_entrega(cod, data_base=hoje_brt)
            if aplicar_limite and (dt_est is None or dt_est > data_limite):
                continue
            valor = round(float(line.get("total_price", line.get("price", 0.0)) or 0.0), 2)
            prazo_txt = _parse_prazo_dias(cod)
            servicos_validos.append((valor, prazo_txt, dt_est, sv.get("label") or "Entrega Bom Ar"))

    if not servicos_validos:
        return {"disponivel_cep": False, "motivo_bloqueio": "prazo_excedido"}

    valor, prazo_txt, dt_est, label = min(servicos_validos, key=lambda x: x[0])
    return {
        "disponivel_cep": True,
        "frete_entrega": valor,
        "prazo_entrega": prazo_txt,
        "data_entrega_iso": dt_est.isoformat() if dt_est else None,
        "data_entrega_br": dt_est.strftime("%d/%m/%Y") if dt_est else None,
        "frete_efetivo": valor,
        "modo_frete": "entrega",
        "retirada_goiania": None,
        "label_frete": label,
    }


def _obter_regras_pagamento_bomar(session: requests.Session, loja: LojaConfig) -> Tuple[float, int]:
    """Consulta desconto percentual de PIX e máximo de parcelas sem juros na Bom Ar."""
    desconto_pix_pct = 10.0
    max_parcelas = 10
    try:
        r = session.post(
            f"{loja.base_url}/_api/modules/list_payments",
            json={"amount": {"subtotal": 3000.0, "total": 3000.0}},
            timeout=10,
        )
        if r.status_code == 200:
            pix_pcts = []
            parcs = []
            for bloco in r.json().get("result") or []:
                for gw in (bloco.get("response") or {}).get("payment_gateways") or []:
                    lbl = (gw.get("label") or "").lower()
                    code = ((gw.get("payment_method") or {}).get("code") or "").lower()
                    disc = gw.get("discount") or {}
                    if ("pix" in lbl or code == "account_deposit") and disc.get("type") == "percentage":
                        try:
                            pix_pcts.append(float(disc.get("value") or 0.0))
                        except (TypeError, ValueError):
                            pass
                    for opt in gw.get("installment_options") or []:
                        if not opt.get("tax"):
                            parcs.append(int(opt.get("number") or 1))
            if pix_pcts:
                desconto_pix_pct = max(pix_pcts)
            if parcs:
                max_parcelas = max(parcs)
    except Exception as exc:
        logger.debug("Fallback pagamento Bom Ar: %s", exc)
    return desconto_pix_pct, max_parcelas


def coletar_loja_bomar(loja: LojaConfig) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Coleta catálogo via sitemap-catalog.xml, preços PIX/10x e frete real da Bom Ar Condicionado (Goiânia)."""
    session = requests.Session()
    session.headers.update(HEADERS_PADRAO)

    try:
        sm = session.get(f"{loja.base_url}/sitemap-catalog.xml", timeout=12)
        if sm.status_code != 200:
            return [], {
                "loja_id": loja.id,
                "loja_nome": loja.nome,
                "loja_tipo": loja.tipo,
                "cidade": loja.cidade_loja,
                "observacao": loja.observacao,
                "url": loja.base_url,
                "produtos_varridos": 0,
                "candidatos_elegiveis": 0,
                "ofertas_com_frete_cep": 0,
                "status": "erro",
            }
        todas_urls = re.findall(r"<loc>(.*?)</loc>", sm.text)
    except Exception as exc:
        logger.debug("Erro sitemap Bom Ar: %s", exc)
        return [], {
            "loja_id": loja.id,
            "loja_nome": loja.nome,
            "loja_tipo": loja.tipo,
            "cidade": loja.cidade_loja,
            "observacao": loja.observacao,
            "url": loja.base_url,
            "produtos_varridos": 0,
            "candidatos_elegiveis": 0,
            "ofertas_com_frete_cep": 0,
            "status": "erro",
        }

    # Filtrar URLs candidatas de produto das capacidades e marcas monitoradas
    urls_candidatas = [
        u
        for u in todas_urls
        if any(b in u.lower() for b in ("9000", "12000", "18000", "22000", "24000"))
        and any(m in u.lower() for m in ("gree", "lg", "midea", "samsung", "carrier"))
    ]

    desconto_pix_pct, max_parcelas = _obter_regras_pagamento_bomar(session, loja)
    ofertas_finais: List[Dict[str, Any]] = []
    elegiveis = 0

    def _processar_bomar(url_prod: str) -> Optional[Dict[str, Any]]:
        nonlocal elegiveis
        try:
            r = session.get(url_prod, timeout=12)
            if r.status_code != 200:
                return None
            html_txt = r.content.decode("utf-8", errors="replace")
            ld_prod = None
            for bloco in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', html_txt, re.S):
                if '"Product"' not in bloco:
                    continue
                try:
                    parsed = json.loads(bloco)
                    if isinstance(parsed, dict) and parsed.get("@type") == "Product":
                        ld_prod = parsed
                        break
                except Exception:
                    continue
            if not ld_prod:
                return None

            offers = ld_prod.get("offers") or {}
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            if "InStock" not in str(offers.get("availability") or ""):
                return None

            preco_parc = round(float(offers.get("price") or 0.0), 2)
            if preco_parc <= 0:
                return None

            titulo = (ld_prod.get("name") or "").strip()
            brand_obj = ld_prod.get("brand") or {}
            marca_raw = brand_obj.get("name") if isinstance(brand_obj, dict) else str(brand_obj or "")
            desc = (ld_prod.get("description") or "").strip()

            prod_norm: Dict[str, Any] = {
                "productName": titulo,
                "brand": marca_raw,
                "description": desc,
            }
            # Extrair ficha técnica estruturada embutida na página da Bom Ar
            for m_spec in re.finditer(r'"([a-z0-9_]+)":(\[\{"text":[^\]]+\])', html_txt):
                chave_spec = m_spec.group(1)
                if chave_spec not in (
                    "classificacao_energetica",
                    "funcoes",
                    "dimensoes_evaporadora",
                    "tipo",
                    "ciclo",
                    "voltagem",
                    "tecnologia",
                ):
                    continue
                try:
                    valores = [str(item.get("text", "")).strip() for item in json.loads(m_spec.group(2)) if item.get("text")]
                except Exception:
                    continue
                if not valores:
                    continue
                if chave_spec == "classificacao_energetica":
                    prod_norm["Classificacao Energetica"] = valores
                elif chave_spec == "dimensoes_evaporadora":
                    prod_norm["Dimensoes Evaporadora"] = valores
                elif chave_spec == "tipo":
                    prod_norm["Tipo"] = valores
                elif chave_spec == "ciclo":
                    prod_norm["Ciclo"] = valores
                elif chave_spec == "voltagem":
                    prod_norm["Voltagem"] = valores
                elif chave_spec == "tecnologia":
                    prod_norm["Tecnologia"] = valores
                elif chave_spec == "funcoes":
                    if any("wi-fi" in v.lower() or "wifi" in v.lower() for v in valores):
                        prod_norm["Wi-Fi"] = ["Sim"]

            meta = classificar_produto(prod_norm)
            if not meta:
                return None

            preco_pix = round(preco_parc * (1.0 - desconto_pix_pct / 100.0), 2)
            if preco_pix < meta["preco_minimo_sanidade"]:
                return None

            elegiveis += 1

            pids = re.findall(r'&quot;_id&quot;:\[0,&quot;([a-f0-9]{24})&quot;\]', html_txt)
            if not pids:
                return None
            pid = pids[0]
            sku = str(ld_prod.get("sku") or pid)

            sim = _simular_frete_bomar(session, loja, pid, sku, preco_parc, quantidade=1)
            if not sim or not sim.get("disponivel_cep"):
                return None

            frete_1x = sim["frete_efetivo"]
            frete_2x = None
            if meta["categoria"] in ("split_9k", "split_12k"):
                sim2 = _simular_frete_bomar(session, loja, pid, sku, preco_parc, quantidade=2)
                if sim2 and sim2.get("disponivel_cep"):
                    frete_2x = sim2["frete_efetivo"]

            img_field = ld_prod.get("image") or ""
            if isinstance(img_field, list):
                img_url = str(img_field[0]) if img_field else ""
            elif isinstance(img_field, dict):
                img_url = str(img_field.get("url") or "")
            else:
                img_url = str(img_field)

            total_pix_1x = round(preco_pix + frete_1x, 2)
            total_parc_1x = round(preco_parc + frete_1x, 2)

            oferta = {k: v for k, v in meta.items() if k != "preco_minimo_sanidade"}
            oferta.update(
                {
                    "loja_id": loja.id,
                    "loja_nome": loja.nome,
                    "loja_base_nome": loja.nome,
                    "loja_tipo": loja.tipo,
                    "loja_cidade": loja.cidade_loja,
                    "produto_id": pid,
                    "sku_id": sku,
                    "seller_id": "1",
                    "seller_nome": loja.nome,
                    "titulo": titulo,
                    "modelo_ref": sku,
                    "link": offers.get("url") or url_prod,
                    "imagem": img_url,
                    "preco_pix": preco_pix,
                    "preco_parcelado": preco_parc,
                    "preco_lista": preco_parc,
                    "max_parcelas_sem_juros": max_parcelas,
                    "valor_parcela_sem_juros": round(preco_parc / max(max_parcelas, 1), 2),
                    "desconto_pix_pct": round(desconto_pix_pct, 1),
                    "frete_entrega": sim.get("frete_entrega"),
                    "prazo_entrega": sim.get("prazo_entrega"),
                    "data_entrega_iso": sim.get("data_entrega_iso"),
                    "data_entrega_br": sim.get("data_entrega_br"),
                    "frete_1x": frete_1x,
                    "frete_2x": frete_2x,
                    "modo_frete": sim.get("modo_frete"),
                    "retirada_goiania": None,
                    "total_pix_com_frete": total_pix_1x,
                    "total_parcelado_com_frete": total_parc_1x,
                    "total_pix_retirada": None,
                    "total_2x_pix_com_frete": (
                        round(preco_pix * 2 + frete_2x, 2)
                        if frete_2x is not None
                        else round(total_pix_1x * 2, 2)
                    ),
                }
            )
            return oferta
        except Exception as exc:
            logger.debug("Erro produto Bom Ar %s: %s", url_prod, exc)
            return None

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_processar_bomar, u) for u in urls_candidatas]
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                ofertas_finais.append(res)

    resumo = {
        "loja_id": loja.id,
        "loja_nome": loja.nome,
        "loja_tipo": loja.tipo,
        "cidade": loja.cidade_loja,
        "observacao": loja.observacao,
        "url": loja.base_url,
        "produtos_varridos": len(todas_urls),
        "candidatos_elegiveis": elegiveis,
        "ofertas_com_frete_cep": len(ofertas_finais),
        "status": "ok",
    }
    return ofertas_finais, resumo


def coletar_loja(loja: LojaConfig) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Despacha a coleta conforme a plataforma da loja configurada."""
    if loja.plataforma == "dufrio":
        return coletar_loja_dufrio(loja)
    if loja.plataforma == "leroy":
        return coletar_loja_leroy(loja)
    if loja.plataforma == "bomar":
        return coletar_loja_bomar(loja)
    return coletar_loja_vtex(loja)

