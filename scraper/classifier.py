"""Classificação rigorosa de produtos de ar-condicionado a partir de metadados VTEX."""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from .config import (
    MARCAS_CASSETE,
    MARCAS_PERMITIDAS,
    MARCAS_SPLITS,
    MAX_PROFUNDIDADE_CASSETE_CM,
    PRECO_MINIMO_CATEGORIA,
)

# Palavras-chave que desclassificam imediatamente o anúncio (não é aparelho completo da categoria)
TERMOS_EXCLUIDOS = (
    "multi split",
    "multi-split",
    "multisplit",
    "bi split",
    "bi-split",
    "bisplit",
    "tri split",
    "tri-split",
    "trisplit",
    "quadri split",
    "quadri-split",
    "quadrisplit",
    "penta split",
    "penta-split",
    "pentasplit",
    "servico de instalacao",
    "instalacao de ar",
    "limpeza de ar",
    "higienizacao",
    "manutencao",
    "controle remoto",
    "placa principal",
    "placa eletronica",
    "placa inversora",
    "motor ventilador",
    "compressor",
    "suporte para",
    "suporte de",
    "capa protetora",
    "defletor",
    "kit instalacao",
    "kit wi-fi",
    "kit wifi",
    "modulo wi-fi",
    "modulo wifi",
    "adaptador wi-fi",
    "adaptador wifi",
    "bomba de dreno",
    "cortina de ar",
    "climatizador",
    "portatil",
    "ar janela",
    "de janela",
    "janela ",
    "piso teto",
    "piso-teto",
    "duto ",
    "dutado",
    "vrf",
    "vrv",
    "4 vias",
    "quatro vias",
    "8 vias",
    "oito vias",
    "360",
    "round way",
    "grelha ",
    "painel frontal",
    "painel para cassete",
    "painel cassete",
    "somente evaporadora",
    "so evaporadora",
    "apenas evaporadora",
    "somente condensadora",
    "so condensadora",
    "apenas condensadora",
    "unidade interna",
    "unidade externa",
    "lavadora",
    "lava e seca",
    "geladeira",
    "refrigerador",
    "micro-ondas",
    "microondas",
    "smart tv",
    "fogao",
    "purificador",
    "umidificador",
    "+ kit",
    "com kit",
    "outlet",
)

# Linhas conhecidas com Wi-Fi integrado de fábrica (quando o título omite "Wi-Fi")
LINHAS_WIFI_INTEGRADO = (
    "windfree connect",
    "windfree ai",
    "wind free connect",
    "wind free ai",
    "windfree pro",
    "windfree black",
    "windfree powervolt",
    "dual inverter voice",
    "ai voice",
    "voice +ai",
    "voice + ai",
    "smart ai",
    "artcool",
    "xtreme save connect",
    "ai ecomaster",
    "ecomaster",
    "airvolution connect",
    "ai airvolution",
    "airvolution ai",
    "lite conectado",
    "inverter conectado",
    "g-top connection",
    "g-top auto",
    "g-diamond",
    "g-side auto",
    "g-prime",
    "thinq",
    "smartthings",
    "smart home",
    "msmarthome",
    "smarthome",
    "gree+",
)

# Modelos conhecidos que NÃO têm Wi-Fi integrado (para evitar falso positivo)
TERMOS_SEM_WIFI_EXPLICITO = (
    "sem wi-fi",
    "sem wifi",
    "nao possui wi-fi",
    "nao possui wifi",
    "wi-fi: nao",
    "wifi: nao",
)


def normalizar(texto: str) -> str:
    """Remove acentos, espaços múltiplos e converte para minúsculas."""
    if not texto:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(texto))
    sem_acento = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


def _extrair_specs_dict(produto: Dict[str, Any]) -> Dict[str, str]:
    """Extrai pares chave -> valor dos atributos customizados do JSON VTEX."""
    specs: Dict[str, str] = {}
    ignorar = {
        "items",
        "categories",
        "categoriesIds",
        "productClusters",
        "clusterHighlights",
        "searchableClusters",
        "allSpecifications",
        "allSpecificationsGroups",
    }
    for chave, valor in produto.items():
        if chave in ignorar:
            continue
        if isinstance(valor, list) and valor and all(isinstance(v, str) for v in valor):
            specs[normalizar(chave)] = normalizar(" ".join(valor))
        elif isinstance(valor, str) and chave not in ("description", "metaTagDescription"):
            specs[normalizar(chave)] = normalizar(valor)
    return specs


def detectar_marca(produto: Dict[str, Any]) -> Optional[str]:
    """Identifica se o produto pertence a uma das marcas permitidas (inclui Carrier para Cassete)."""
    brand_raw = normalizar(produto.get("brand", ""))
    titulo = normalizar(produto.get("productName", ""))

    # Se o produto menciona Carrier (ex.: Cassete 1 Via Carrier cadastrado como Springer Midea), priorizar Carrier
    if re.search(r"\bcarrier\b", brand_raw) or re.search(r"\bcarrier\b", titulo):
        return "Carrier"

    for marca in MARCAS_PERMITIDAS:
        m = marca.lower()
        if brand_raw == m or m in brand_raw.split():
            return marca
    # Fallback no título (ex.: loja que cadastra brand genérica)
    for marca in MARCAS_PERMITIDAS:
        m = marca.lower()
        if re.search(rf"\b{re.escape(m)}\b", titulo):
            return marca
    return None


def _tem_termo_excluido(titulo_norm: str) -> bool:
    for termo in TERMOS_EXCLUIDOS:
        if termo in titulo_norm:
            return True
    # Excluir anúncios que começam explicitamente com evaporadora/condensadora
    if re.match(r"^(evaporadora|condensadora|painel|grelha|kit|servico)\b", titulo_norm):
        return True
    # Excluir combinação tipo "9000 + 12000" ou "2x 9000" (multi-split sem o rótulo)
    if re.search(r"\b\d{1,2}\.?000\s*\+\s*\d{1,2}\.?000\b", titulo_norm):
        return True
    if re.search(r"\b\d+x\s*(evap|hi[- ]?wall|cassete|9\.?000|12\.?000|18\.?000)", titulo_norm):
        return True
    return False


def _detectar_btus(titulo_norm: str, specs: Dict[str, str]) -> Optional[int]:
    """Extrai a capacidade nominal em BTUs."""
    fontes = [titulo_norm]
    for k, v in specs.items():
        if any(w in k for w in ("capaci", "btu", "potenc")):
            fontes.append(v)

    for texto in fontes:
        # Padrão explícito: 9.000, 9000, 12.000, 12000, 18.000, 22.000, 24.000
        for btu in (24000, 22000, 18000, 12000, 9000):
            milhar = btu // 1000
            if re.search(rf"\b{milhar}\.?000\b", texto):
                return btu
            if re.search(rf"\b{milhar}\s*k\b", texto) and "btu" in texto:
                return btu
    return None


def _eh_inverter(titulo_norm: str, specs: Dict[str, str], desc_norm: str) -> bool:
    if "inverter" in titulo_norm:
        return True
    for k, v in specs.items():
        if "inverter" in k and ("sim" in v or "inverter" in v):
            return True
        if any(w in k for w in ("tecnolog", "compressor", "tipo")) and "inverter" in v:
            return True
    if "tecnologia inverter" in desc_norm or "dual inverter" in desc_norm or "digital inverter" in desc_norm:
        return True
    return False


def _eh_cassete_1_via(titulo_norm: str, specs: Dict[str, str], desc_norm: str) -> bool:
    """Verifica se é especificamente um Ar-Condicionado Cassete de 1 Via."""
    e_cassete = "cassete" in titulo_norm or "k7" in titulo_norm
    if not e_cassete:
        for k, v in specs.items():
            if "tipo" in k and ("cassete" in v or "k7" in v):
                e_cassete = True
                break
    if not e_cassete:
        return False

    # Precisa indicar 1 via explicitamente (ou linha conhecida exclusivamente 1 via, como Gree G-Línea)
    padrao_1_via = r"\b(1\s*via|uma\s*via|1-via|1via|one\s*way|one-way|g-linea|g\s*linea)\b"
    if re.search(padrao_1_via, titulo_norm):
        return True
    for k, v in specs.items():
        if re.search(padrao_1_via, v):
            return True
    if re.search(r"cassete\s+(de\s+)?1\s*via", desc_norm):
        return True
    return False


def _detectar_voltagem(titulo_norm: str, specs: Dict[str, str], sku_name_norm: str) -> str:
    """Retorna '220V', '127V', 'Bivolt' ou 'Desconhecida'."""
    texto = f"{titulo_norm} {sku_name_norm}"
    for k, v in specs.items():
        if any(w in k for w in ("volt", "tensa", "alimenta")):
            texto += f" {v}"
    if "bivolt" in texto:
        return "Bivolt"
    tem_220 = bool(re.search(r"\b220\s*v?\b", texto))
    tem_127 = bool(re.search(r"\b(110|127)\s*v?\b", texto))
    if tem_220 and not tem_127:
        return "220V"
    if tem_127 and not tem_220:
        return "127V"
    if tem_220 and tem_127:
        return "Bivolt"
    return "Desconhecida"


def _detectar_ciclo(titulo_norm: str, specs: Dict[str, str]) -> str:
    """Retorna 'Frio', 'Quente/Frio' ou 'Desconhecido'."""
    for k, v in specs.items():
        if "ciclo" in k:
            if "quente" in v or "q/f" in v or "reverso" in v:
                return "Quente/Frio"
            if "frio" in v:
                return "Frio"
    if re.search(r"\b(quente\s*[/e-]\s*frio|quente\s+frio|q/f|q\.f\.|ciclo\s+reverso)\b", titulo_norm):
        return "Quente/Frio"
    if re.search(r"\b(so\s+frio|frio)\b", titulo_norm):
        return "Frio"
    return "Desconhecido"


def _detectar_wifi(titulo_norm: str, specs: Dict[str, str], desc_norm: str) -> Tuple[bool, str]:
    """Retorna (tem_wifi, detalhe)."""
    texto_combinado = f"{titulo_norm} {' '.join(f'{k}: {v}' for k, v in specs.items())}"
    for neg in TERMOS_SEM_WIFI_EXPLICITO:
        if neg in texto_combinado:
            return False, "Não"

    # Atributo dedicado de Wi-Fi
    for k, v in specs.items():
        if any(w in k for w in ("wi-fi", "wifi", "conectividade", "smart")):
            if any(neg in v for neg in ("nao", "opcional", "vendido separadamente")):
                if "opcional" in v:
                    return False, "Opcional"
                return False, "Não"
            if any(pos in v for pos in ("sim", "wi-fi", "wifi", "integrado", "embutido", "thinq", "smartthings")):
                return True, "Integrado"

    # Checar no título
    if re.search(r"\b(wi-?fi|wifi|thinq|smartthings)\b", titulo_norm):
        if "opcional" in titulo_norm or "sem wi" in titulo_norm:
            return False, "Opcional"
        return True, "Integrado"

    # Linhas conhecidas com Wi-Fi integrado de fábrica
    for linha in LINHAS_WIFI_INTEGRADO:
        if linha in titulo_norm:
            return True, "Integrado (linha smart)"

    # Descrição explícita (evitando falso positivo de "wi-fi opcional")
    if re.search(r"wi-?fi\s+(integrado|embutido|nativo)|conectividade\s+wi-?fi|controle\s+por\s+wi-?fi|aplicativo\s+(lg\s+thinq|smartthings|smarthome|gree\+)", desc_norm):
        if "wi-fi opcional" not in desc_norm and "wifi opcional" not in desc_norm:
            return True, "Integrado (descrição)"

    return False, "Não informado"


def _detectar_classe_energetica(titulo_norm: str, specs: Dict[str, str], desc_norm: str) -> str:
    """Extrai a classificação energética (INMETRO/Procel), ex.: 'A', 'B', ou 'Não informada'."""
    for k, v in specs.items():
        if any(w in k for w in ("classifica", "procel", "eficiencia", "selo", "energ")):
            m = re.search(r"\bclasse\s*([a-f])\b", v)
            if m:
                return m.group(1).upper()
            if v.strip() in ("a", "b", "c", "d", "e", "f"):
                return v.strip().upper()
            if v.strip().startswith("a ") or v.strip().startswith("a-") or v.strip().startswith("a("):
                return "A"
            m2 = re.search(r"\b([a-f])\b", v)
            if m2 and "eficiencia" not in v[:3]:
                return m2.group(1).upper()

    # Procurar na descrição
    m_desc = re.search(r"classificacao\s+energetica\s*[:\-]?\s*([a-f])\b|selo\s+procel\s*[:\-]?\s*([a-f])\b|eficiencia\s+energetica\s*[:\-]?\s*classe\s*([a-f])\b", desc_norm)
    if m_desc:
        letra = next(g for g in m_desc.groups() if g)
        return letra.upper()

    # Linhas Inverter R-32 modernas das 4 marcas (LG Dual Inverter Voice/AI, Samsung WindFree, Midea Xtreme Save/AI Ecomaster, Gree G-Top Auto/G-Diamond/G-Side)
    if any(
        linha in titulo_norm
        for linha in (
            "windfree",
            "dual inverter",
            "ai voice",
            "xtreme save",
            "ecomaster",
            "airvolution",
            "g-top",
            "g-diamond",
            "g-side",
        )
    ):
        return "A*"  # Classe A confirmada pela linha Inverter R-32 do fabricante
    return "Não informada"


# Dimensões oficiais de referência da evaporadora (em cm) para Cassete 1 Via das 5 marcas
# quando anúncios de marketplace omitem a ficha técnica na API VTEX.
DIMENSOES_CASSETE_REFERENCIA: Dict[str, Dict[str, float]] = {
    "LG": {
        "rebaixo_forro_cm": 13.2,
        "profundidade_horizontal_cm": 45.0,
        "largura_cm": 118.0,
    },
    "Midea": {
        "rebaixo_forro_cm": 13.0,
        "profundidade_horizontal_cm": 45.0,
        "largura_cm": 118.0,
    },
    "Carrier": {
        "rebaixo_forro_cm": 13.0,
        "profundidade_horizontal_cm": 45.0,
        "largura_cm": 118.0,
    },
    "Gree": {
        "rebaixo_forro_cm": 18.3,
        "profundidade_horizontal_cm": 39.5,
        "largura_cm": 99.7,
    },
    "Samsung": {
        "rebaixo_forro_cm": 13.5,
        "profundidade_horizontal_cm": 41.0,
        "largura_cm": 120.0,
    },
}


def _converter_para_cm(valor: float, texto_unidade: str) -> float:
    """Converte um valor numérico em mm ou cm para centímetros."""
    if "mm" in texto_unidade or valor >= 100.0:
        # Heurística segura: se >= 150 ou explicitamente mm, converter mm -> cm
        if "mm" in texto_unidade or valor >= 150.0:
            return round(valor / 10.0, 1)
    return round(valor, 1)


def extrair_dimensoes_cassete(
    specs: Dict[str, str],
    desc_norm: str,
    marca: str,
) -> Dict[str, Any]:
    """
    Extrai as 3 medidas da evaporadora do Cassete 1 Via (em cm):
      - rebaixo_forro_cm: altura/profundidade vertical embutida no entreforro (menor eixo)
      - profundidade_horizontal_cm: profundidade horizontal no plano do teto/sanca (eixo médio)
      - largura_cm: comprimento frontal da evaporadora (maior eixo)
    Usa a ficha técnica da loja quando válida e cai para tabela oficial do fabricante se ausente.
    """
    triplas_encontradas: List[List[float]] = []

    # 1. Buscar campo composto tipo "13,2 x 118 x 45" ou "997×183×395mm" para evaporadora/interna
    for k, v in specs.items():
        if not any(w in k for w in ("evaporadora", "interna")):
            continue
        if any(w in k for w in ("condensadora", "externa", "grelha", "painel", "embalagem", "peso")):
            continue
        nums = re.findall(r"\d+(?:[.,]\d+)?", v)
        if len(nums) >= 3:
            vals_raw = [float(n.replace(",", ".")) for n in nums[:3]]
            unidade_ctx = f"{k} {v}"
            # Se qualquer eixo >= 200 ou mencionar mm, todos os 3 estão em mm
            em_mm = "mm" in unidade_ctx or max(vals_raw) >= 200.0
            vals_cm = [round(x / 10.0, 1) if em_mm else round(x, 1) for x in vals_raw]
            vals_cm.sort()
            # Sanidade física para evaporadora de Cassete 1 Via: min 10-45cm, mid 25-75cm, max 65-160cm
            if 10.0 <= vals_cm[0] <= 45.0 and 25.0 <= vals_cm[1] <= 75.0 and 65.0 <= vals_cm[2] <= 160.0:
                triplas_encontradas.append(vals_cm)

    # 2. Buscar campos separados (Altura / Largura / Comprimento ou Profundidade Evaporadora)
    if not triplas_encontradas:
        partes: List[float] = []
        for k, v in specs.items():
            if not any(w in k for w in ("evaporadora", "interna")):
                continue
            if any(w in k for w in ("condensadora", "externa", "grelha", "painel", "embalagem", "peso")):
                continue
            if any(w in k for w in ("altura", "largura", "comprimento", "profundidade")):
                m = re.search(r"(\d+(?:[.,]\d+)?)", v)
                if m:
                    num = float(m.group(1).replace(",", "."))
                    cm = _converter_para_cm(num, f"{k} {v}")
                    if 10.0 <= cm <= 160.0:
                        partes.append(cm)
        if len(partes) >= 3:
            vals_cm = sorted(partes[:3])
            if 10.0 <= vals_cm[0] <= 45.0 and 25.0 <= vals_cm[1] <= 75.0 and 65.0 <= vals_cm[2] <= 160.0:
                triplas_encontradas.append(vals_cm)

    # 3. Buscar na descrição (ex.: "unidade interna (997x183x395 mm)")
    if not triplas_encontradas:
        m_desc = re.search(
            r"(?:evaporadora|unidade\s+interna)[^0-9]{0,25}(\d+(?:[.,]\d+)?)\s*[x×]\s*(\d+(?:[.,]\d+)?)\s*[x×]\s*(\d+(?:[.,]\d+)?)\s*(mm|cm)?",
            desc_norm,
        )
        if m_desc:
            vals_raw = [float(m_desc.group(i).replace(",", ".")) for i in (1, 2, 3)]
            unid = m_desc.group(4) or ""
            em_mm = unid == "mm" or max(vals_raw) >= 200.0
            vals_cm = sorted(round(x / 10.0, 1) if em_mm else round(x, 1) for x in vals_raw)
            if 10.0 <= vals_cm[0] <= 45.0 and 25.0 <= vals_cm[1] <= 75.0 and 65.0 <= vals_cm[2] <= 160.0:
                triplas_encontradas.append(vals_cm)

    if triplas_encontradas:
        rebaixo, prof_horiz, largura = triplas_encontradas[0]
        fonte = "ficha_loja"
    else:
        ref = DIMENSOES_CASSETE_REFERENCIA.get(marca)
        if not ref:
            return {}
        rebaixo = ref["rebaixo_forro_cm"]
        prof_horiz = ref["profundidade_horizontal_cm"]
        largura = ref["largura_cm"]
        fonte = "referencia_fabricante"

    return {
        "rebaixo_forro_cm": rebaixo,
        "profundidade_horizontal_cm": prof_horiz,
        "largura_cm": largura,
        "fonte": fonte,
        "atende_rebaixo_30cm": rebaixo <= MAX_PROFUNDIDADE_CASSETE_CM,
        "atende_horizontal_30cm": prof_horiz <= MAX_PROFUNDIDADE_CASSETE_CM,
    }


def classificar_produto(produto: Dict[str, Any], sku_name: str = "") -> Optional[Dict[str, Any]]:
    """
    Valida e classifica um produto VTEX em uma das 4 categorias alvo:
      - split_9k
      - split_12k
      - cassete_18k
      - cassete_24k (inclui Gree G-Línea 22.000 BTUs sinalizado)
    Retorna dict de metadados classificados ou None se não atender aos critérios.
    """
    marca = detectar_marca(produto)
    if not marca:
        return None

    titulo_orig = produto.get("productName") or ""
    titulo_norm = normalizar(titulo_orig)
    sku_norm = normalizar(sku_name)
    desc_norm = normalizar(produto.get("description") or "")
    specs = _extrair_specs_dict(produto)

    if _tem_termo_excluido(titulo_norm):
        return None

    btus = _detectar_btus(titulo_norm, specs)
    if btus not in (9000, 12000, 18000, 22000, 24000):
        return None

    if not _eh_inverter(titulo_norm, specs, desc_norm):
        return None

    voltagem = _detectar_voltagem(titulo_norm, specs, sku_norm)
    # Preferência do usuário: 220V (aceita Bivolt ou não informada em cassete; rejeita 127V)
    if voltagem == "127V":
        return None

    ciclo = _detectar_ciclo(titulo_norm, specs)
    tem_wifi, wifi_detalhe = _detectar_wifi(titulo_norm, specs, desc_norm)
    classe = _detectar_classe_energetica(titulo_norm, specs, desc_norm)

    eh_cassete = _eh_cassete_1_via(titulo_norm, specs, desc_norm)
    dimensoes_evaporadora: Optional[Dict[str, Any]] = None

    if eh_cassete:
        if marca not in MARCAS_CASSETE:
            return None
        if btus == 18000:
            categoria = "cassete_18k"
        elif btus in (22000, 24000):
            # 22.000 BTUs entra para Gree (G-Línea 1 Via) e Carrier (40KVQOA22C5)
            if btus == 22000 and marca not in ("Gree", "Carrier"):
                return None
            categoria = "cassete_24k"
        else:
            return None
        # Extrair dimensões e exigir profundidade/rebaixo vertical <= 30 cm
        dimensoes_evaporadora = extrair_dimensoes_cassete(specs, desc_norm, marca)
        if dimensoes_evaporadora and not dimensoes_evaporadora["atende_rebaixo_30cm"]:
            return None
        # No Cassete 1 Via, aceita Frio e Quente/Frio (pois LG/Samsung/Carrier costumam ter Q/F)
    else:
        if marca not in MARCAS_SPLITS:
            return None
        # Não pode ser cassete de outro tipo (ex.: cassete genérico sem 1 via)
        if "cassete" in titulo_norm or "k7" in titulo_norm:
            return None
        if btus == 9000:
            categoria = "split_9k"
        elif btus == 12000:
            categoria = "split_12k"
        else:
            return None

        # Splits 9k e 12k: exigir Só Frio (ou não especificado que não seja Quente/Frio), Classe A e Wi-Fi!
        if ciclo == "Quente/Frio":
            return None
        if not tem_wifi:
            return None
        if classe not in ("A", "A*"):
            return None

    return {
        "categoria": categoria,
        "marca": marca,
        "btus": btus,
        "inverter": True,
        "classe_energetica": classe,
        "wifi": tem_wifi,
        "wifi_detalhe": wifi_detalhe,
        "voltagem": voltagem if voltagem != "Desconhecida" else "220V",
        "ciclo": ciclo if ciclo != "Desconhecido" else ("Frio" if not eh_cassete else "Verificar"),
        "cassete_1_via": eh_cassete,
        "dimensoes_evaporadora": dimensoes_evaporadora,
        "preco_minimo_sanidade": PRECO_MINIMO_CATEGORIA[categoria],
    }


def extrair_precos_vtex(
    commertial_offer: Dict[str, Any],
    sim_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Extrai preço parcelado sem juros e menor preço à vista (PIX/Boleto/1x) de uma oferta VTEX.
    Verifica Installments + PromotionTeasers + Teasers da simulação.
    """
    preco_base = float(commertial_offer.get("Price") or 0.0)
    preco_lista = float(commertial_offer.get("ListPrice") or preco_base)
    if preco_base <= 0:
        return {}

    installments: List[Dict[str, Any]] = commertial_offer.get("Installments") or []

    # 1. Menor valor à vista (1x / Pix / Boleto) encontrado na tabela de parcelas
    candidatos_avista = [preco_base]
    for inst in installments:
        num = inst.get("NumberOfInstallments")
        total = float(inst.get("TotalValuePlusInterestRate") or inst.get("Value") or 0.0)
        nome_pag = normalizar(f"{inst.get('PaymentSystemName', '')} {inst.get('Name', '')}")
        if total > 0 and (num == 1 or "pix" in nome_pag or "boleto" in nome_pag):
            candidatos_avista.append(total)

    preco_pix = min(candidatos_avista)

    # 2. Checar descontos percentuais de Pix/1x em PromotionTeasers (ex.: Poloar 5% em 1x)
    teasers = list(commertial_offer.get("PromotionTeasers") or [])
    if sim_data:
        teasers.extend(sim_data.get("ratesAndBenefitsData", {}).get("teaser") or [])

    for teaser in teasers:
        nome_t = normalizar(teaser.get("Name") or teaser.get("name") or "")
        if any(w in nome_t for w in ("pix", "a vista", "avista", "boleto", "em 1x", "1x")):
            # Tentar extrair percentual dos parâmetros estruturados ou do nome
            params = (
                (teaser.get("Effects") or teaser.get("effects") or {}).get("Parameters")
                or (teaser.get("Effects") or teaser.get("effects") or {}).get("parameters")
                or []
            )
            pct = None
            for p in params:
                pname = normalizar(p.get("Name") or p.get("name") or "")
                if "percentualdiscount" in pname:
                    try:
                        pct = float(str(p.get("Value") or p.get("value")).replace(",", "."))
                    except (ValueError, TypeError):
                        pass
            if pct is None:
                m_pct = re.search(r"(\d+(?:[.,]\d+)?)\s*%", nome_t)
                if m_pct:
                    pct = float(m_pct.group(1).replace(",", "."))
            if pct and 0 < pct <= 25:
                valor_desc = round(preco_base * (1.0 - pct / 100.0), 2)
                if valor_desc < preco_pix:
                    preco_pix = valor_desc

    # 3. Melhor parcelamento sem juros
    sem_juros = [
        i
        for i in installments
        if float(i.get("InterestRate") or 0.0) == 0.0
        and int(i.get("NumberOfInstallments") or 0) >= 1
        and float(i.get("TotalValuePlusInterestRate") or 0.0) > 0
    ]
    if sem_juros:
        melhor_parc = max(sem_juros, key=lambda x: int(x.get("NumberOfInstallments") or 0))
        max_parcelas = int(melhor_parc["NumberOfInstallments"])
        valor_parcela = round(float(melhor_parc["Value"]), 2)
        preco_parcelado = round(float(melhor_parc["TotalValuePlusInterestRate"]), 2)
    else:
        max_parcelas = 1
        valor_parcela = round(preco_base, 2)
        preco_parcelado = round(preco_base, 2)

    desconto_pix_pct = (
        round((1.0 - preco_pix / preco_parcelado) * 100.0, 1)
        if preco_parcelado > 0 and preco_pix < preco_parcelado
        else 0.0
    )

    return {
        "preco_pix": round(preco_pix, 2),
        "preco_parcelado": round(preco_parcelado, 2),
        "preco_lista": round(preco_lista, 2),
        "max_parcelas_sem_juros": max_parcelas,
        "valor_parcela_sem_juros": valor_parcela,
        "desconto_pix_pct": desconto_pix_pct,
    }
