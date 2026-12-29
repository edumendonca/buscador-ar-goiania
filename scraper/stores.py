"""Conectores para busca de catálogo e simulação real de frete para o CEP 74911-110."""

from __future__ import annotations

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
    LojaConfig,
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
