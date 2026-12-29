"""Orquestrador principal do buscador de preços de ar-condicionado (CEP 74911-110 / Goiânia)."""

from __future__ import annotations

import argparse
import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import (
    CEP_DESTINO,
    CEP_FORMATADO,
    CIDADE_REFERENCIA,
    DATA_LIMITE_ENTREGA_BR,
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
