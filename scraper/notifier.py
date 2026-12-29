"""Notificações opcionais por Telegram e E-mail (SMTP) com os menores preços encontrados."""

from __future__ import annotations

import html
import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger(__name__)


def brl(valor: Optional[float]) -> str:
    if valor is None:
        return "—"
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


LABELS_RECORDES = {
    "split_9k": "Split 9.000 BTUs",
    "split_12k": "Split 12.000 BTUs",
    "cassete_18k": "Cassete 1 Via 18.000 BTUs",
    "cassete_24k": "Cassete 1 Via 24.000 / 22.000 BTUs",
    "combo_18k": "Pacote completo c/ Cassete 18k",
    "combo_24k": "Pacote completo c/ Cassete 24k/22k",
}


def _texto_status_recorde(rec: Optional[Dict[str, Any]]) -> str:
    if not rec:
        return ""
    st = rec.get("status")
    if st == "novo_recorde":
        economia = abs(float(rec.get("diferenca_vs_anterior") or 0.0))
        pct = abs(float(rec.get("diferenca_pct") or 0.0))
        return (
            f"\n• 🏆 <b>NOVO MENOR PREÇO HISTÓRICO!</b> "
            f"(caiu {brl(economia)} / -{pct:.1f}% vs {brl(rec.get('menor_anterior'))})"
        )
    if st == "igual_recorde":
        return "\n• ✅ <i>Igual ao menor preço já encontrado até agora</i>"
    if st == "acima_recorde":
        diff = float(rec.get("diferenca_vs_anterior") or 0.0)
        data_curta = str(rec.get("data_menor_historico") or "").split(" ")[0]
        return (
            f"\n• 📈 <i>+{brl(diff)} acima do menor histórico "
            f"({brl(rec.get('menor_historico'))} em {html.escape(data_curta)})</i>"
        )
    return ""


def _linha_oferta_tg(
    titulo_cat: str,
    oferta: Optional[Dict[str, Any]],
    qtd: int = 1,
    recorde: Optional[Dict[str, Any]] = None,
) -> str:
    if not oferta:
        return f"<b>{html.escape(titulo_cat)}</b>\n• Nenhuma oferta disponível no CEP 74911-110\n"

    frete = oferta.get("frete_1x", 0.0)
    frete_txt = "Frete GRÁTIS" if frete == 0 else f"Frete {brl(frete)}"
    data_ent = oferta.get("data_entrega_br")
    prazo_txt = f" · entrega até {data_ent}" if data_ent else ""
    retirada = oferta.get("retirada_goiania")
    ret_txt = " · Retira em Goiânia GRÁTIS" if retirada and retirada.get("preco", 1) == 0 else ""

    dims = oferta.get("dimensoes_evaporadora")
    dims_txt = ""
    if dims:
        dims_txt = (
            f"\n• Dimensões evap.: rebaixo/alt. <b>{dims['rebaixo_forro_cm']:.1f} cm</b> (≤ 30 cm) · "
            f"prof. horiz. {dims['profundidade_horizontal_cm']:.1f} cm · larg. {dims['largura_cm']:.1f} cm"
        )

    linha_qtd = ""
    if qtd == 2:
        total_2x = oferta.get("total_2x_pix_com_frete")
        frete_2x = oferta.get("frete_2x")
        f2_txt = "Frete GRÁTIS" if frete_2x == 0 else (f"frete 2 un.: {brl(frete_2x)}" if frete_2x is not None else "frete estimado 2x")
        linha_qtd = f"\n• <b>2 unidades c/ frete: {brl(total_2x)}</b> ({f2_txt})"

    parc = f"{oferta.get('max_parcelas_sem_juros', 1)}x de {brl(oferta.get('valor_parcela_sem_juros'))} sem juros ({brl(oferta.get('total_parcelado_com_frete'))} c/ frete)"
    rec_txt = _texto_status_recorde(recorde)

    return (
        f"<b>{html.escape(titulo_cat)}</b>{rec_txt}\n"
        f"• <b>{brl(oferta['total_pix_com_frete'])}</b> no PIX c/ frete "
        f"({brl(oferta['preco_pix'])} + {frete_txt}{prazo_txt}{ret_txt})\n"
        f"• Parcelado: {parc}{linha_qtd}{dims_txt}\n"
        f"• {html.escape(oferta['marca'])} — {html.escape(oferta['titulo'][:72])}\n"
        f"• Loja: {html.escape(oferta['loja_nome'])} ({html.escape(oferta['loja_cidade'])})\n"
        f"• <a href=\"{html.escape(oferta['link'])}\">Comprar agora</a>\n"
    )


def montar_mensagem_telegram(dados: Dict[str, Any], dashboard_url: str = "") -> str:
    cats = dados.get("categorias", {})
    top9 = (cats.get("split_9k") or [None])[0]
    top12 = (cats.get("split_12k") or [None])[0]
    top18 = (cats.get("cassete_18k") or [None])[0]
    top24 = (cats.get("cassete_24k") or [None])[0]

    comp = dados.get("comparativo_cassete", {})
    combo = dados.get("combo_total", {})
    recordes = dados.get("recordes_historicos") or {}
    rec_itens = recordes.get("itens") or {}

    partes = []

    if recordes.get("tem_novo_recorde"):
        linhas_rec = ["<b>🚨🏆 NOVO MENOR PREÇO HISTÓRICO ENCONTRADO!</b>"]
        for chave in recordes.get("novos_recordes") or []:
            info = rec_itens.get(chave) or {}
            nome = LABELS_RECORDES.get(chave, chave)
            economia = abs(float(info.get("diferenca_vs_anterior") or 0.0))
            pct = abs(float(info.get("diferenca_pct") or 0.0))
            linhas_rec.append(
                f"• <b>{html.escape(nome)}</b>: {brl(info.get('preco_atual'))} "
                f"(recorde anterior: {brl(info.get('menor_anterior'))} · <b>-{brl(economia)} / -{pct:.1f}%</b>)"
            )
        partes.append("\n".join(linhas_rec) + "\n")

    partes.extend(
        [
            f"<b>❄️ Radar de Ar-Condicionado — Goiânia (CEP {dados['cep_formatado']})</b>",
            f"<i>Atualizado em {html.escape(dados['atualizado_brt'])}</i>\n",
            _linha_oferta_tg("1) Split 9.000 BTUs Inverter Classe A + Wi-Fi (precisa de 2 un.)", top9, qtd=2, recorde=rec_itens.get("split_9k")),
            _linha_oferta_tg("2) Split 12.000 BTUs Inverter Classe A + Wi-Fi (precisa de 2 un.)", top12, qtd=2, recorde=rec_itens.get("split_12k")),
            _linha_oferta_tg("3A) Cassete 1 Via 18.000 BTUs Inverter", top18, qtd=1, recorde=rec_itens.get("cassete_18k")),
            _linha_oferta_tg("3B) Cassete 1 Via 24.000 BTUs Inverter (incl. Gree 22k)", top24, qtd=1, recorde=rec_itens.get("cassete_24k")),
        ]
    )

    if comp.get("diferenca_pix_com_frete") is not None:
        dif = comp["diferenca_pix_com_frete"]
        sinal = "+" if dif >= 0 else "-"
        partes.append(
            f"<b>📊 Comparativo Cassete 1 Via (18k vs 24k):</b>\n"
            f"• Diferença (24k vs 18k): <b>{sinal}{brl(abs(dif))}</b> ({comp.get('diferenca_percentual', 0):+.1f}%)\n"
        )

    if combo.get("com_cassete_18k_pix") or combo.get("com_cassete_24k_pix"):
        r18 = rec_itens.get("combo_18k") or {}
        r24 = rec_itens.get("combo_24k") or {}
        tag18 = " 🏆 <b>NOVO RECORDE!</b>" if r18.get("novo_recorde") else ""
        tag24 = " 🏆 <b>NOVO RECORDE!</b>" if r24.get("novo_recorde") else ""
        partes.append(
            "<b>🧾 Estimativa do Pacote Completo (2× 9k + 2× 12k + 1× Cassete):</b>\n"
            f"• Com Cassete 18k: <b>{brl(combo.get('com_cassete_18k_pix'))}</b> (PIX c/ frete){tag18}\n"
            f"• Com Cassete 24k: <b>{brl(combo.get('com_cassete_24k_pix'))}</b> (PIX c/ frete){tag24}\n"
        )

    if dashboard_url:
        partes.append(f"🔗 <a href=\"{html.escape(dashboard_url)}\">Abrir painel completo com todas as lojas</a>")

    return "\n".join(partes)


def enviar_telegram(dados: Dict[str, Any]) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        logger.info("Telegram não configurado (defina TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID).")
        return False

    dashboard_url = os.getenv("DASHBOARD_URL", "").strip()
    mensagem = montar_mensagem_telegram(dados, dashboard_url=dashboard_url)

    resp = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": mensagem,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=15,
    )
    if resp.status_code == 200:
        logger.info("Alerta enviado com sucesso no Telegram.")
        return True
    logger.error("Erro ao enviar Telegram (%s): %s", resp.status_code, resp.text[:300])
    return False


def enviar_email(dados: Dict[str, Any]) -> bool:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587") or "587")
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    email_to = os.getenv("EMAIL_TO", "").strip()

    if not all([smtp_host, smtp_user, smtp_pass, email_to]):
        logger.info("E-mail SMTP não configurado (defina SMTP_HOST, SMTP_USER, SMTP_PASS, EMAIL_TO).")
        return False

    dashboard_url = os.getenv("DASHBOARD_URL", "").strip()
    corpo_html = montar_mensagem_telegram(dados, dashboard_url=dashboard_url).replace("\n", "<br>")

    recordes = dados.get("recordes_historicos") or {}
    prefixo = "🚨 MENOR PREÇO HISTÓRICO! " if recordes.get("tem_novo_recorde") else ""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"{prefixo}Radar Ar-Condicionado Goiânia — {dados['atualizado_brt']}"
    msg["From"] = smtp_user
    msg["To"] = email_to
    msg.attach(MIMEText(f"<div style='font-family:sans-serif;line-height:1.6'>{corpo_html}</div>", "html", "utf-8"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, [e.strip() for e in email_to.split(",") if e.strip()], msg.as_string())
        logger.info("Alerta enviado por e-mail para %s.", email_to)
        return True
    except Exception as exc:
        logger.error("Erro ao enviar e-mail: %s", exc)
        return False


def notificar_se_configurado(dados: Dict[str, Any]) -> Dict[str, bool]:
    return {
        "telegram": enviar_telegram(dados),
        "email": enviar_email(dados),
    }
