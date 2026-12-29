"""Orquestrador principal do buscador de preços de ar-condicionado (CEP 74911-110 / Goiânia)."""

from __future__ import annotations

import argparse
import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus

from .classifier import normalizar
from .config import (
    BENCHMARK_MARKETPLACES,
    BENCHMARK_MARKETPLACES_DATA,
    CEP_DESTINO,
    CEP_FORMATADO,
    CIDADE_REFERENCIA,
    DATA_LIMITE_ENTREGA_BR,
    ENDERECOS_LOJAS_GOIANIA,
    LOJAS,
    LOJAS_FISICAS_REFERENCIA_GOIANIA,
    MARCAS_PERMITIDAS,
    MAX_PROFUNDIDADE_CASSETE_CM,
    QUANTIDADES_COMBO,
)
from .notifier import brl, notificar_se_configurado
from .stores import coletar_loja

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

BRT = timezone(timedelta(hours=-3))
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "docs" / "data"
MAX_HISTORICO = 180  # ~90 dias com 2 execuções/dia


def _deduplicar_ofertas(ofertas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove duplicatas do mesmo produto na mesma loja mantendo o menor preço PIX+frete."""
    por_chave: Dict[str, Dict[str, Any]] = {}
    for of in ofertas:
        chave = f"{of['loja_id']}::{of['sku_id']}"
        anterior = por_chave.get(chave)
        if not anterior or of["total_pix_com_frete"] < anterior["total_pix_com_frete"]:
            por_chave[chave] = of
    return list(por_chave.values())


def _calcular_comparativo_cassete(
    ofertas_18k: List[Dict[str, Any]],
    ofertas_24k: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Monta comparação direta entre Cassete 1 Via 18.000 BTUs e 24.000 BTUs (geral e por marca)."""
    top_18 = ofertas_18k[0] if ofertas_18k else None
    top_24 = ofertas_24k[0] if ofertas_24k else None

    diferenca = None
    diferenca_pct = None
    if top_18 and top_24:
        diferenca = round(top_24["total_pix_com_frete"] - top_18["total_pix_com_frete"], 2)
        if top_18["total_pix_com_frete"] > 0:
            diferenca_pct = round((diferenca / top_18["total_pix_com_frete"]) * 100.0, 1)

    por_marca = []
    for marca in MARCAS_PERMITIDAS:
        m18 = next((o for o in ofertas_18k if o["marca"] == marca), None)
        m24 = next((o for o in ofertas_24k if o["marca"] == marca), None)
        if not m18 and not m24:
            continue
        dif_m = (
            round(m24["total_pix_com_frete"] - m18["total_pix_com_frete"], 2)
            if (m18 and m24)
            else None
        )
        por_marca.append(
            {
                "marca": marca,
                "melhor_18k": m18,
                "melhor_24k": m24,
                "diferenca_pix_com_frete": dif_m,
                "observacao": (
                    "Linha Gree G-Línea 1 Via utiliza 22.000 BTUs no lugar de 24.000 BTUs"
                    if marca == "Gree" and m24 and m24.get("btus") == 22000
                    else ""
                ),
            }
        )

    return {
        "melhor_18k": top_18,
        "melhor_24k": top_24,
        "diferenca_pix_com_frete": diferenca,
        "diferenca_percentual": diferenca_pct,
        "por_marca": por_marca,
    }


def _calcular_combo_total(categorias: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """Calcula o custo mínimo do pacote completo: 2x 9k + 2x 12k + 1x Cassete (18k ou 24k)."""
    top9 = categorias["split_9k"][0] if categorias["split_9k"] else None
    top12 = categorias["split_12k"][0] if categorias["split_12k"] else None
    top18 = categorias["cassete_18k"][0] if categorias["cassete_18k"] else None
    top24 = categorias["cassete_24k"][0] if categorias["cassete_24k"] else None

    custo_2x_9k_pix = top9["total_2x_pix_com_frete"] if top9 else None
    custo_2x_12k_pix = top12["total_2x_pix_com_frete"] if top12 else None

    custo_2x_9k_parc = (
        round(top9["preco_parcelado"] * 2 + (top9["frete_2x"] if top9["frete_2x"] is not None else top9["frete_1x"] * 2), 2)
        if top9
        else None
    )
    custo_2x_12k_parc = (
        round(top12["preco_parcelado"] * 2 + (top12["frete_2x"] if top12["frete_2x"] is not None else top12["frete_1x"] * 2), 2)
        if top12
        else None
    )

    splits_pix = (
        round(custo_2x_9k_pix + custo_2x_12k_pix, 2)
        if (custo_2x_9k_pix is not None and custo_2x_12k_pix is not None)
        else None
    )
    splits_parc = (
        round(custo_2x_9k_parc + custo_2x_12k_parc, 2)
        if (custo_2x_9k_parc is not None and custo_2x_12k_parc is not None)
        else None
    )

    return {
        "quantidades": QUANTIDADES_COMBO,
        "custo_2x_9k_pix": custo_2x_9k_pix,
        "custo_2x_12k_pix": custo_2x_12k_pix,
        "custo_2x_9k_parcelado": custo_2x_9k_parc,
        "custo_2x_12k_parcelado": custo_2x_12k_parc,
        "subtotal_splits_pix": splits_pix,
        "subtotal_splits_parcelado": splits_parc,
        "com_cassete_18k_pix": (
            round(splits_pix + top18["total_pix_com_frete"], 2)
            if (splits_pix is not None and top18)
            else None
        ),
        "com_cassete_24k_pix": (
            round(splits_pix + top24["total_pix_com_frete"], 2)
            if (splits_pix is not None and top24)
            else None
        ),
        "com_cassete_18k_parcelado": (
            round(splits_parc + top18["total_parcelado_com_frete"], 2)
            if (splits_parc is not None and top18)
            else None
        ),
        "com_cassete_24k_parcelado": (
            round(splits_parc + top24["total_parcelado_com_frete"], 2)
            if (splits_parc is not None and top24)
            else None
        ),
    }


def _identificar_familia_modelo(oferta: Dict[str, Any]) -> Tuple[str, str]:
    """Retorna (chave_familia, rotulo_curto) para deduplicar modelos distintos no Top 2."""
    marca = oferta.get("marca", "")
    titulo_n = normalizar(oferta.get("titulo", ""))
    cat = oferta.get("categoria", "")
    btu_lbl = "9.000 BTUs" if cat == "split_9k" else (
        "12.000 BTUs" if cat == "split_12k" else (
            "18.000 BTUs" if cat == "cassete_18k" else f"{oferta.get('btus', 24000):,}".replace(",", ".") + " BTUs"
        )
    )

    if cat in ("cassete_18k", "cassete_24k"):
        if marca == "Carrier":
            return "carrier_cassete", f"Carrier Cassete 1 Via Inverter {btu_lbl}"
        if marca == "Gree":
            return "gree_glinea", f"Gree G-Línea Cassete 1 Via Inverter {btu_lbl}"
        if marca == "LG":
            return "lg_cassete", f"LG Cassete 1 Via Inverter {btu_lbl}"
        if marca == "Midea":
            return "midea_cassete", f"Midea Cassete 1 Via Inverter {btu_lbl}"
        if marca == "Samsung":
            return "samsung_cassete", f"Samsung WindFree Cassete 1 Via {btu_lbl}"
        return f"{marca.lower()}_cassete", f"{marca} Cassete 1 Via {btu_lbl}"

    if marca == "Gree":
        if "g-top" in titulo_n or "g top" in titulo_n:
            return "gree_gtop", f"Gree G-Top Auto Inverter {btu_lbl}"
        if "g-side" in titulo_n or "g side" in titulo_n:
            return "gree_gside", f"Gree G-Side Auto Inverter {btu_lbl}"
        if "g-diamond" in titulo_n or "g diamond" in titulo_n:
            return "gree_gdiamond", f"Gree G-Diamond Inverter {btu_lbl}"
    elif marca == "Midea":
        if "airvolution" in titulo_n:
            return "midea_airvolution", f"Midea AI AirVolution Inverter {btu_lbl}"
        if "ecomaster" in titulo_n:
            return "midea_ecomaster", f"Midea AI Ecomaster Inverter {btu_lbl}"
        if "xtreme" in titulo_n:
            return "midea_xtreme", f"Midea Xtreme Save Inverter {btu_lbl}"
    elif marca == "LG":
        if "voice" in titulo_n:
            return "lg_voice", f"LG Dual Inverter Voice +AI {btu_lbl}"
        if "artcool" in titulo_n:
            return "lg_artcool", f"LG Artcool Inverter {btu_lbl}"
    elif marca == "Samsung":
        if "windfree" in titulo_n or "wind free" in titulo_n:
            return "samsung_windfree", f"Samsung WindFree AI Inverter {btu_lbl}"

    chave_fb = f"{marca.lower()}_{re_slug(titulo_n)[:24]}"
    return chave_fb, f"{marca} {btu_lbl}"


def re_slug(texto: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in texto).strip("_")


def _urls_busca_modelo_marketplaces(rotulo_modelo: str) -> Dict[str, Dict[str, Any]]:
    """Gera links diretos de busca por modelo nos 3 marketplaces com bloqueio anti-robô."""
    q_ml = quote_plus(rotulo_modelo).replace("+", "-")
    q_plus = quote_plus(rotulo_modelo)
    return {
        "mercadolivre": {
            "preco_txt": "Consultar no ML",
            "detalhe": "Busca direta pré-filtrada (conferir frete p/ 74911-110)",
            "url": f"https://lista.mercadolivre.com.br/{q_ml}",
            "destaque": False,
        },
        "magalu": {
            "preco_txt": "Consultar no Magalu",
            "detalhe": "Busca direta pré-filtrada (+ frete ou retira Goiânia)",
            "url": f"https://www.magazineluiza.com.br/busca/{q_plus}/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "Consultar no Carrefour",
            "detalhe": "Busca direta pré-filtrada (+ frete)",
            "url": f"https://www.carrefour.com.br/busca/{q_plus}",
            "destaque": False,
        },
    }


def _calcular_comparativo_marketplaces(categorias: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """
    Seleciona os 2 modelos distintos mais baratos de cada categoria no radar atual
    e associa os preços/links verificados em Mercado Livre, Magalu e Carrefour.
    """
    meta_cats = [
        ("split_9k", "Split 9.000 BTUs (Inverter · Classe A · Wi-Fi · 220V Frio)"),
        ("split_12k", "Split 12.000 BTUs (Inverter · Classe A · Wi-Fi · 220V Frio)"),
        ("cassete_18k", "Cassete 1 Via 18.000 BTUs (Inverter · 220V · Rebaixo ≤ 30 cm)"),
        ("cassete_24k", "Cassete 1 Via 24.000 / 22.000 BTUs (Inverter · 220V · Rebaixo ≤ 30 cm)"),
    ]

    blocos: List[Dict[str, Any]] = []
    for cat_key, cat_titulo in meta_cats:
        modelos_cat: List[Dict[str, Any]] = []
        familias_vistas = set()

        for of in categorias.get(cat_key, []):
            if of.get("frete_a_confirmar"):
                continue
            fam, rotulo = _identificar_familia_modelo(of)
            if fam in familias_vistas:
                continue
            familias_vistas.add(fam)

            mkt = BENCHMARK_MARKETPLACES.get((cat_key, fam)) or _urls_busca_modelo_marketplaces(rotulo)
            modelos_cat.append(
                {
                    "rank_modelo": len(modelos_cat) + 1,
                    "familia": fam,
                    "modelo_label": rotulo,
                    "marca": of.get("marca"),
                    "titulo_radar": of.get("titulo"),
                    "preco_radar": of.get("total_pix_com_frete"),
                    "preco_pix_radar": of.get("preco_pix"),
                    "frete_radar": of.get("frete_1x"),
                    "loja_radar": of.get("loja_nome"),
                    "loja_tipo_radar": of.get("loja_tipo"),
                    "prazo_radar": of.get("data_entrega_br"),
                    "link_radar": of.get("link"),
                    "tem_benchmark_manual": (cat_key, fam) in BENCHMARK_MARKETPLACES,
                    "marketplaces": mkt,
                }
            )
            if len(modelos_cat) >= 2:
                break

        blocos.append(
            {
                "categoria": cat_key,
                "titulo": cat_titulo,
                "modelos": modelos_cat,
            }
        )

    return {
        "data_verificacao": BENCHMARK_MARKETPLACES_DATA,
        "nota": (
            "Preços de Mercado Livre, Magalu e Carrefour são de pesquisa manual nos anúncios indexados "
            "(sem frete calculado para o CEP 74911-110 — confirme frete e prazo até 15/01 ao clicar). "
            "Os preços da coluna 'Radar Automático' já incluem frete real para o CEP 74911-110."
        ),
        "categorias": blocos,
    }


def _calcular_guia_visita_goiania(
    categorias: Dict[str, List[Dict[str, Any]]],
    combo_total_online: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Calcula o combo completo (2x 9k + 2x 12k + 1x Cassete) em cada loja física de Goiânia
    (retirando no balcão só no PIX vs com entrega) e monta as recomendações de visita.
    """
    lojas_gyn_ids = [l.id for l in LOJAS if l.tipo == "fisica_goiania"]
    lojas_nomes = {l.id: l.nome for l in LOJAS}
    lojas_urls = {l.id: l.base_url for l in LOJAS}

    tabela: List[Dict[str, Any]] = []
    for lid in lojas_gyn_ids:
        itens_loja: Dict[str, Optional[Dict[str, Any]]] = {}
        tem_algum = False
        for cat in ("split_9k", "split_12k", "cassete_18k", "cassete_24k"):
            cand = next(
                (
                    o
                    for o in categorias.get(cat, [])
                    if o.get("loja_id") == lid
                    and o.get("loja_tipo") == "fisica_goiania"
                    and not o.get("frete_a_confirmar")
                ),
                None,
            )
            itens_loja[cat] = cand
            if cand:
                tem_algum = True

        if not tem_algum:
            continue

        o9, o12, o18, o24 = (
            itens_loja["split_9k"],
            itens_loja["split_12k"],
            itens_loja["cassete_18k"],
            itens_loja["cassete_24k"],
        )

        splits_ret = (
            round(o9["preco_pix"] * 2 + o12["preco_pix"] * 2, 2)
            if (o9 and o12)
            else None
        )
        splits_frete = (
            round(o9["total_2x_pix_com_frete"] + o12["total_2x_pix_com_frete"], 2)
            if (o9 and o12)
            else None
        )

        c18_ret = round(splits_ret + o18["preco_pix"], 2) if (splits_ret is not None and o18) else None
        c18_frete = round(splits_frete + o18["total_pix_com_frete"], 2) if (splits_frete is not None and o18) else None
        c24_ret = round(splits_ret + o24["preco_pix"], 2) if (splits_ret is not None and o24) else None
        c24_frete = round(splits_frete + o24["total_pix_com_frete"], 2) if (splits_frete is not None and o24) else None

        meta_end = ENDERECOS_LOJAS_GOIANIA.get(lid, {})
        tabela.append(
            {
                "loja_id": lid,
                "loja_nome": lojas_nomes.get(lid, lid),
                "url": lojas_urls.get(lid, ""),
                "endereco": meta_end.get("endereco", "Goiânia - GO"),
                "telefone": meta_end.get("telefone", ""),
                "horario": meta_end.get("horario", ""),
                "maps_url": meta_end.get("maps_url", ""),
                "destaque_visita": meta_end.get("destaque_visita", ""),
                "tem_combo_18k": c18_ret is not None,
                "tem_combo_24k": c24_ret is not None,
                "splits_retirando": splits_ret,
                "splits_com_frete": splits_frete,
                "combo_18k_retirando": c18_ret,
                "combo_18k_com_frete": c18_frete,
                "combo_24k_retirando": c24_ret,
                "combo_24k_com_frete": c24_frete,
                "frete_gratis": bool(
                    (not o9 or o9["frete_1x"] == 0)
                    and (not o12 or o12["frete_1x"] == 0)
                    and (not o18 or o18["frete_1x"] == 0)
                    and (not o24 or o24["frete_1x"] == 0)
                ),
                "melhor_9k": (
                    {
                        "marca": o9["marca"],
                        "titulo": o9["titulo"],
                        "preco_pix": o9["preco_pix"],
                        "total_com_frete": o9["total_pix_com_frete"],
                        "prazo": o9.get("data_entrega_br"),
                        "link": o9["link"],
                    }
                    if o9
                    else None
                ),
                "melhor_12k": (
                    {
                        "marca": o12["marca"],
                        "titulo": o12["titulo"],
                        "preco_pix": o12["preco_pix"],
                        "total_com_frete": o12["total_pix_com_frete"],
                        "prazo": o12.get("data_entrega_br"),
                        "link": o12["link"],
                    }
                    if o12
                    else None
                ),
                "melhor_18k": (
                    {
                        "marca": o18["marca"],
                        "titulo": o18["titulo"],
                        "preco_pix": o18["preco_pix"],
                        "total_com_frete": o18["total_pix_com_frete"],
                        "prazo": o18.get("data_entrega_br"),
                        "link": o18["link"],
                    }
                    if o18
                    else None
                ),
                "melhor_24k": (
                    {
                        "marca": o24["marca"],
                        "titulo": o24["titulo"],
                        "preco_pix": o24["preco_pix"],
                        "total_com_frete": o24["total_pix_com_frete"],
                        "prazo": o24.get("data_entrega_br"),
                        "link": o24["link"],
                    }
                    if o24
                    else None
                ),
            }
        )

    # Ordenar: lojas com combo completo primeiro (pelo menor combo 18k retirando), depois incompletas
    tabela.sort(
        key=lambda x: (
            0 if x["tem_combo_18k"] else 1,
            x["combo_18k_retirando"] if x["combo_18k_retirando"] is not None else 999999.0,
            x["loja_nome"],
        )
    )

    completas_18k = [x for x in tabela if x["tem_combo_18k"]]
    completas_24k = [x for x in tabela if x["tem_combo_24k"]]
    vencedora_18k = min(completas_18k, key=lambda x: x["combo_18k_retirando"]) if completas_18k else None
    vencedora_24k = min(completas_24k, key=lambda x: x["combo_24k_retirando"]) if completas_24k else None

    # Combinação local ótima (comprando cada item na loja física mais barata de Goiânia retirando/frete grátis)
    def _melhor_local_retira(cat: str) -> Optional[Dict[str, Any]]:
        cands = [
            o
            for o in categorias.get(cat, [])
            if o.get("loja_tipo") == "fisica_goiania" and not o.get("frete_a_confirmar")
        ]
        if not cands:
            return None
        return min(cands, key=lambda o: o["preco_pix"])

    m9_loc = _melhor_local_retira("split_9k")
    m12_loc = _melhor_local_retira("split_12k")
    m18_loc = _melhor_local_retira("cassete_18k")
    m24_loc = _melhor_local_retira("cassete_24k")

    combo_local_18k = (
        round(m9_loc["preco_pix"] * 2 + m12_loc["preco_pix"] * 2 + m18_loc["preco_pix"], 2)
        if (m9_loc and m12_loc and m18_loc)
        else None
    )
    combo_local_24k = (
        round(m9_loc["preco_pix"] * 2 + m12_loc["preco_pix"] * 2 + m24_loc["preco_pix"], 2)
        if (m9_loc and m12_loc and m24_loc)
        else None
    )

    econ_local_vs_online_18k = (
        round(combo_total_online["com_cassete_18k_pix"] - combo_local_18k, 2)
        if (combo_local_18k is not None and combo_total_online.get("com_cassete_18k_pix") is not None)
        else None
    )
    econ_local_vs_online_24k = (
        round(combo_total_online["com_cassete_24k_pix"] - combo_local_24k, 2)
        if (combo_local_24k is not None and combo_total_online.get("com_cassete_24k_pix") is not None)
        else None
    )

    bomar_row = next((x for x in tabela if x["loja_id"] == "bomar"), None)

    return {
        "lojas": tabela,
        "vencedora_18k": {
            "loja_id": vencedora_18k["loja_id"],
            "loja_nome": vencedora_18k["loja_nome"],
            "endereco": vencedora_18k["endereco"],
            "telefone": vencedora_18k["telefone"],
            "maps_url": vencedora_18k["maps_url"],
            "combo_retirando": vencedora_18k["combo_18k_retirando"],
            "combo_com_frete": vencedora_18k["combo_18k_com_frete"],
            "cassete_pix": vencedora_18k["melhor_18k"]["preco_pix"] if vencedora_18k["melhor_18k"] else None,
            "cassete_marca": vencedora_18k["melhor_18k"]["marca"] if vencedora_18k["melhor_18k"] else "",
        }
        if vencedora_18k
        else None,
        "vencedora_24k": {
            "loja_id": vencedora_24k["loja_id"],
            "loja_nome": vencedora_24k["loja_nome"],
            "endereco": vencedora_24k["endereco"],
            "telefone": vencedora_24k["telefone"],
            "maps_url": vencedora_24k["maps_url"],
            "combo_retirando": vencedora_24k["combo_24k_retirando"],
            "combo_com_frete": vencedora_24k["combo_24k_com_frete"],
            "cassete_pix": vencedora_24k["melhor_24k"]["preco_pix"] if vencedora_24k["melhor_24k"] else None,
            "cassete_marca": vencedora_24k["melhor_24k"]["marca"] if vencedora_24k["melhor_24k"] else "",
        }
        if vencedora_24k
        else None,
        "roteiro_anhanguera": {
            "titulo": "Melhor Roteiro (3 especialistas em 1 manhã)",
            "loja_ancora": "Bom Ar Condicionado",
            "endereco": ENDERECOS_LOJAS_GOIANIA["bomar"]["endereco"],
            "telefone": ENDERECOS_LOJAS_GOIANIA["bomar"]["telefone"],
            "maps_url": ENDERECOS_LOJAS_GOIANIA["bomar"]["maps_url"],
            "vizinhas": [
                "Frigelar — Av. Anhanguera, 7150 (a 50 metros da Bom Ar!)",
                "Catral — Rua 246, 450, Setor Coimbra (a 5 minutos)",
            ],
            "combo_24k_retirando": bomar_row["combo_24k_retirando"] if bomar_row else None,
            "combo_18k_retirando": bomar_row["combo_18k_retirando"] if bomar_row else None,
        },
        "combinacao_local_otima": {
            "combo_18k": combo_local_18k,
            "combo_24k": combo_local_24k,
            "economia_vs_online_18k": econ_local_vs_online_18k,
            "economia_vs_online_24k": econ_local_vs_online_24k,
            "split_9k": {
                "loja": m9_loc["loja_nome"],
                "marca": m9_loc["marca"],
                "total_2x": round(m9_loc["preco_pix"] * 2, 2),
                "frete_gratis": m9_loc["frete_1x"] == 0,
                "link": m9_loc["link"],
            }
            if m9_loc
            else None,
            "split_12k": {
                "loja": m12_loc["loja_nome"],
                "marca": m12_loc["marca"],
                "total_2x": round(m12_loc["preco_pix"] * 2, 2),
                "frete_gratis": m12_loc["frete_1x"] == 0,
                "link": m12_loc["link"],
            }
            if m12_loc
            else None,
            "cassete_18k": {
                "loja": m18_loc["loja_nome"],
                "marca": m18_loc["marca"],
                "preco_pix": m18_loc["preco_pix"],
                "link": m18_loc["link"],
            }
            if m18_loc
            else None,
            "cassete_24k": {
                "loja": m24_loc["loja_nome"],
                "marca": m24_loc["marca"],
                "preco_pix": m24_loc["preco_pix"],
                "link": m24_loc["link"],
            }
            if m24_loc
            else None,
        },
    }


def _carregar_historico() -> List[Dict[str, Any]]:
    history_path = DATA_DIR / "history.json"
    if not history_path.exists():
        return []
    try:
        dados = json.loads(history_path.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except Exception:
        return []


def calcular_recordes_historicos(
    historico_anterior: List[Dict[str, Any]],
    atuais: Dict[str, Optional[float]],
    timestamp_atual_brt: str,
) -> Dict[str, Any]:
    """
    Compara os menores preços da coleta atual com todos os pontos anteriores em history.json.
    Sinaliza:
      - 'novo_recorde': estritamente menor que o menor preço já encontrado antes
      - 'igual_recorde': empatado com o menor preço já encontrado
      - 'acima_recorde': mais caro que o menor preço já encontrado (mostra diferença e data)
      - 'primeira_coleta': ainda não há histórico anterior para comparar
    """
    mapeamento_hist = {
        "split_9k": "split_9k_min",
        "split_12k": "split_12k_min",
        "cassete_18k": "cassete_18k_min",
        "cassete_24k": "cassete_24k_min",
        "combo_18k": "combo_18k",
        "combo_24k": "combo_24k",
    }

    itens: Dict[str, Dict[str, Any]] = {}
    novos_recordes: List[str] = []

    for chave, campo_hist in mapeamento_hist.items():
        preco_atual = atuais.get(chave)
        if preco_atual is None:
            itens[chave] = {
                "preco_atual": None,
                "menor_anterior": None,
                "data_menor_anterior": None,
                "menor_historico": None,
                "data_menor_historico": None,
                "novo_recorde": False,
                "no_menor_historico": False,
                "diferenca_vs_anterior": None,
                "diferenca_pct": None,
                "status": "indisponivel",
            }
            continue

        anteriores = [
            (float(p[campo_hist]), p.get("timestamp_brt", ""))
            for p in historico_anterior
            if p.get(campo_hist) is not None
        ]

        if not anteriores:
            itens[chave] = {
                "preco_atual": round(preco_atual, 2),
                "menor_anterior": None,
                "data_menor_anterior": None,
                "menor_historico": round(preco_atual, 2),
                "data_menor_historico": timestamp_atual_brt,
                "novo_recorde": False,
                "no_menor_historico": True,
                "diferenca_vs_anterior": None,
                "diferenca_pct": None,
                "status": "primeira_coleta",
            }
            continue

        menor_ant, data_ant = min(anteriores, key=lambda x: x[0])
        diff = round(preco_atual - menor_ant, 2)
        diff_pct = round((diff / menor_ant) * 100.0, 1) if menor_ant > 0 else 0.0

        if diff < -0.009:
            status = "novo_recorde"
            novo_recorde = True
            no_menor = True
            menor_hist = round(preco_atual, 2)
            data_hist = timestamp_atual_brt
            novos_recordes.append(chave)
        elif abs(diff) <= 0.009:
            status = "igual_recorde"
            novo_recorde = False
            no_menor = True
            menor_hist = round(menor_ant, 2)
            data_hist = data_ant
        else:
            status = "acima_recorde"
            novo_recorde = False
            no_menor = False
            menor_hist = round(menor_ant, 2)
            data_hist = data_ant

        itens[chave] = {
            "preco_atual": round(preco_atual, 2),
            "menor_anterior": round(menor_ant, 2),
            "data_menor_anterior": data_ant,
            "menor_historico": menor_hist,
            "data_menor_historico": data_hist,
            "novo_recorde": novo_recorde,
            "no_menor_historico": no_menor,
            "diferenca_vs_anterior": diff,
            "diferenca_pct": diff_pct,
            "status": status,
        }

    return {
        "tem_novo_recorde": len(novos_recordes) > 0,
        "novos_recordes": novos_recordes,
        "total_coletas_anteriores": len(historico_anterior),
        "itens": itens,
    }


def _atualizar_historico(
    latest: Dict[str, Any],
    historico_anterior: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    history_path = DATA_DIR / "history.json"
    historico = list(historico_anterior) if historico_anterior is not None else _carregar_historico()

    cats = latest["categorias"]
    ponto = {
        "timestamp_utc": latest["atualizado_utc"],
        "timestamp_brt": latest["atualizado_brt"],
        "split_9k_min": cats["split_9k"][0]["total_pix_com_frete"] if cats["split_9k"] else None,
        "split_12k_min": cats["split_12k"][0]["total_pix_com_frete"] if cats["split_12k"] else None,
        "cassete_18k_min": cats["cassete_18k"][0]["total_pix_com_frete"] if cats["cassete_18k"] else None,
        "cassete_24k_min": cats["cassete_24k"][0]["total_pix_com_frete"] if cats["cassete_24k"] else None,
        "combo_18k": latest["combo_total"]["com_cassete_18k_pix"],
        "combo_24k": latest["combo_total"]["com_cassete_24k_pix"],
    }
    historico.append(ponto)
    historico = historico[-MAX_HISTORICO:]
    history_path.write_text(json.dumps(historico, ensure_ascii=False, indent=2), encoding="utf-8")
    return historico


def executar_coleta(enviar_alertas: bool = False) -> Dict[str, Any]:
    logger.info("Iniciando coleta em %d lojas para CEP %s...", len(LOJAS), CEP_FORMATADO)

    todas_ofertas: List[Dict[str, Any]] = []
    resumos_lojas: List[Dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=6) as pool:
        futuros = {pool.submit(coletar_loja, loja): loja for loja in LOJAS}
        for fut in as_completed(futuros):
            loja = futuros[fut]
            try:
                ofertas, resumo = fut.result()
                todas_ofertas.extend(ofertas)
                resumos_lojas.append(resumo)
                logger.info(
                    "%-16s | varridos=%3d | elegíveis=%2d | c/ frete/CEP=%2d",
                    loja.nome,
                    resumo["produtos_varridos"],
                    resumo["candidatos_elegiveis"],
                    resumo["ofertas_com_frete_cep"],
                )
            except Exception as exc:
                logger.error("Falha geral na loja %s: %s", loja.nome, exc)
                resumos_lojas.append(
                    {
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
                )

    todas_ofertas = _deduplicar_ofertas(todas_ofertas)

    categorias: Dict[str, List[Dict[str, Any]]] = {
        "split_9k": [],
        "split_12k": [],
        "cassete_18k": [],
        "cassete_24k": [],
    }
    for of in todas_ofertas:
        cat = of["categoria"]
        if cat in categorias:
            categorias[cat].append(of)

    # Ordenar cada categoria pelo menor preço à vista (PIX) + frete confirmado até 15/01;
    # ofertas sem cotação automática de frete (ex.: Leroy sem retirada) ficam após as com frete confirmado
    for cat, lista in categorias.items():
        lista.sort(
            key=lambda x: (
                bool(x.get("frete_a_confirmar")),
                x["total_pix_com_frete"],
                x["total_parcelado_com_frete"],
            )
        )

    # Ordenar resumo de lojas colocando físicas em Goiânia primeiro
    resumos_lojas.sort(key=lambda r: (0 if r["loja_tipo"] == "fisica_goiania" else 1, -r["ofertas_com_frete_cep"], r["loja_nome"]))

    agora_utc = datetime.now(timezone.utc)
    agora_brt = agora_utc.astimezone(BRT)
    timestamp_brt = agora_brt.strftime("%d/%m/%Y às %H:%M (Brasília)")

    comparativo_cassete = _calcular_comparativo_cassete(
        categorias["cassete_18k"],
        categorias["cassete_24k"],
    )
    combo_total = _calcular_combo_total(categorias)

    # Comparar menores preços atuais com o histórico anterior para detectar recordes
    historico_anterior = _carregar_historico()
    atuais_para_recorde = {
        "split_9k": categorias["split_9k"][0]["total_pix_com_frete"] if categorias["split_9k"] else None,
        "split_12k": categorias["split_12k"][0]["total_pix_com_frete"] if categorias["split_12k"] else None,
        "cassete_18k": categorias["cassete_18k"][0]["total_pix_com_frete"] if categorias["cassete_18k"] else None,
        "cassete_24k": categorias["cassete_24k"][0]["total_pix_com_frete"] if categorias["cassete_24k"] else None,
        "combo_18k": combo_total["com_cassete_18k_pix"],
        "combo_24k": combo_total["com_cassete_24k_pix"],
    }
    recordes_historicos = calcular_recordes_historicos(
        historico_anterior=historico_anterior,
        atuais=atuais_para_recorde,
        timestamp_atual_brt=timestamp_brt,
    )

    # Melhores ofertas em lojas físicas em Goiânia por categoria
    melhores_fisicas_gyn = {
        cat: next((o for o in lista if o["loja_tipo"] == "fisica_goiania"), None)
        for cat, lista in categorias.items()
    }

    guia_visita_goiania = _calcular_guia_visita_goiania(categorias, combo_total)
    comparativo_marketplaces = _calcular_comparativo_marketplaces(categorias)

    payload = {
        "cep": CEP_DESTINO,
        "cep_formatado": CEP_FORMATADO,
        "cidade_referencia": CIDADE_REFERENCIA,
        "data_limite_entrega_br": DATA_LIMITE_ENTREGA_BR,
        "max_profundidade_cassete_cm": MAX_PROFUNDIDADE_CASSETE_CM,
        "marcas": list(MARCAS_PERMITIDAS),
        "criterios": {
            "voltagem": "220V",
            "prazo_maximo": f"Entrega ou retirada até {DATA_LIMITE_ENTREGA_BR}",
            "splits": "Inverter · Classe Energética A · Wi-Fi · Só Frio",
            "cassete": f"Cassete 1 Via · Inverter · 18.000 vs 24.000 BTUs (incl. Gree 22.000 BTUs) · Rebaixo no forro ≤ {int(MAX_PROFUNDIDADE_CASSETE_CM)} cm",
            "ordenacao_padrao": "Menor preço à vista (PIX) + frete para CEP 74911-110",
        },
        "atualizado_utc": agora_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "atualizado_brt": timestamp_brt,
        "total_ofertas": len(todas_ofertas),
        "categorias": categorias,
        "melhores_fisicas_goiania": melhores_fisicas_gyn,
        "comparativo_cassete": comparativo_cassete,
        "combo_total": combo_total,
        "guia_visita_goiania": guia_visita_goiania,
        "comparativo_marketplaces": comparativo_marketplaces,
        "recordes_historicos": recordes_historicos,
        "lojas_monitoradas": resumos_lojas,
        "lojas_referencia_goiania": LOJAS_FISICAS_REFERENCIA_GOIANIA,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    latest_path = DATA_DIR / "latest.json"
    latest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _atualizar_historico(payload, historico_anterior=historico_anterior)

    _imprimir_resumo_terminal(payload)

    if enviar_alertas:
        notificar_se_configurado(payload)

    return payload


def _imprimir_resumo_terminal(payload: Dict[str, Any]) -> None:
    print("\n" + "=" * 78)
    print(f"RADAR AR-CONDICIONADO GOIÂNIA — CEP {payload['cep_formatado']} — {payload['atualizado_brt']}")
    print("=" * 78)
    titulos = {
        "split_9k": "SPLIT 9.000 BTUs (Inverter · Classe A · Wi-Fi · 220V Frio)",
        "split_12k": "SPLIT 12.000 BTUs (Inverter · Classe A · Wi-Fi · 220V Frio)",
        "cassete_18k": "CASSETE 1 VIA 18.000 BTUs (Inverter · 220V)",
        "cassete_24k": "CASSETE 1 VIA 24.000 BTUs / Gree 22k (Inverter · 220V)",
    }
    for cat, label in titulos.items():
        lista = payload["categorias"][cat]
        print(f"\n▶ {label} ({len(lista)} ofertas)")
        for idx, of in enumerate(lista[:5], 1):
            tag_loja = "🏪 GYN" if of["loja_tipo"] == "fisica_goiania" else "🌐 ONL"
            frete_txt = "GRÁTIS" if of["frete_1x"] == 0 else brl(of["frete_1x"])
            print(
                f"  {idx}. {brl(of['total_pix_com_frete']):>12} (PIX {brl(of['preco_pix'])} + Frete {frete_txt}) "
                f"| {of['max_parcelas_sem_juros']}x {brl(of['valor_parcela_sem_juros'])} "
                f"| [{tag_loja} {of['loja_nome']}] {of['marca']} - {of['titulo'][:52]}"
            )

    combo = payload["combo_total"]
    print("\n" + "-" * 78)
    print(
        f"COMBO TOTAL (2x 9k + 2x 12k + 1x Cassete): "
        f"c/ 18k = {brl(combo['com_cassete_18k_pix'])} | "
        f"c/ 24k = {brl(combo['com_cassete_24k_pix'])}"
    )
    print("=" * 78 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Buscador de preços de ar-condicionado (Goiânia / CEP 74911-110)")
    parser.add_argument("--notify", action="store_true", help="Disparar notificações (Telegram/E-mail) se configuradas")
    args = parser.parse_args()
    executar_coleta(enviar_alertas=args.notify)


if __name__ == "__main__":
    main()
