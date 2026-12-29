"""Configurações centralizadas do buscador de preços de ar-condicionado."""

from dataclasses import dataclass
from datetime import date
from typing import List

CEP_DESTINO = "74911110"
CEP_FORMATADO = "74911-110"
CIDADE_REFERENCIA = "Goiânia / Aparecida de Goiânia - GO"

# Prazo máximo obrigatório para entrega (ou retirada em Goiânia)
DATA_LIMITE_ENTREGA = date(2027, 1, 15)
DATA_LIMITE_ENTREGA_BR = "15/01/2027"

# Feriados nacionais que não contam como dia útil na estimativa da transportadora
FERIADOS_NACIONAIS = {
    date(2026, 12, 25),
    date(2027, 1, 1),
}

# Profundidade máxima de embutimento (rebaixo do forro) do Cassete 1 Via, em cm
MAX_PROFUNDIDADE_CASSETE_CM = 30.0

# Marcas permitidas por tipo de equipamento
MARCAS_SPLITS = ("Gree", "LG", "Midea", "Samsung")
MARCAS_CASSETE = ("Gree", "LG", "Midea", "Samsung", "Carrier")
MARCAS_PERMITIDAS = MARCAS_CASSETE  # união para exibição/filtros

# Quantidades desejadas para o cálculo do combo total
QUANTIDADES_COMBO = {
    "split_9k": 2,
    "split_12k": 2,
    "cassete_18k": 1,
    "cassete_24k": 1,
}

# Preço mínimo de sanidade para evitar acessórios, painéis avulsos ou serviços
PRECO_MINIMO_CATEGORIA = {
    "split_9k": 1200.0,
    "split_12k": 1350.0,
    "cassete_18k": 4500.0,
    "cassete_24k": 5000.0,
}

# Termos de busca executados por loja VTEX para cobrir todas as categorias e marcas
TERMOS_BUSCA_VTEX = [
    "ar-condicionado-inverter-9000",
    "ar-condicionado-inverter-12000",
    "ar-condicionado-9000-wifi",
    "ar-condicionado-12000-wifi",
    "ar-condicionado-lg-9000",
    "ar-condicionado-lg-12000",
    "ar-condicionado-samsung-9000",
    "ar-condicionado-samsung-12000",
    "ar-condicionado-midea-9000",
    "ar-condicionado-midea-12000",
    "ar-condicionado-gree-9000",
    "ar-condicionado-gree-12000",
    "cassete-1-via",
    "cassete-1-via-carrier",
    "cassete-1-via-18000",
    "cassete-1-via-24000",
    "cassete-1-via-22000",
    "cassete-inverter-18000",
    "cassete-inverter-24000",
]

# Termos de busca para a API própria da Dufrio (Wap.store)
TERMOS_BUSCA_DUFRIO = [
    "ar condicionado inverter 9000",
    "ar condicionado inverter 12000",
    "ar condicionado cassete 1 via",
    "cassete 1 via carrier",
    "cassete 1 via lg",
    "cassete 1 via gree",
    "cassete 1 via samsung",
]

# Catálogo monitorado na API regional de Goiânia da Leroy Merlin (/api/v3/products/{id})
LEROY_MERLIN_PRODUCT_IDS = (
    # Split 9.000 BTUs Inverter Wi-Fi Frio 220V (Midea, LG, Gree, Samsung)
    3552467907,  # Midea AI AirVolution 9k Wi-Fi Frio
    3444987306,  # Midea AirVolution Connect 9k Wi-Fi Frio
    3381958627,  # Midea AI Ecomaster 9k Wi-Fi Frio
    3761989108,  # LG Dual Inverter Voice 9k Wi-Fi Frio
    3991854227,  # Gree G-Top Auto Inverter 9k Wi-Fi Frio
    3750819920,  # Gree G-Top Inverter Connection 9k Frio
    1572365191,  # Gree G-Top Auto 9k Frio R-32
    1571729374,  # Samsung WindFree Connect 9k Frio
    1572327278,  # Samsung WindFree AI 9k Frio R-32
    # Split 12.000 BTUs Inverter Wi-Fi Frio 220V (Midea, LG, Gree, Samsung)
    3381958588,  # Midea AI Ecomaster 12k Wi-Fi Frio
    3444987407,  # Midea AirVolution Connect 12k Wi-Fi Frio
    3161080417,  # LG Dual Inverter Voice 12k Wi-Fi Frio
    3991854334,  # Gree G-Top Auto Inverter 12k Wi-Fi Frio (1P Leroy Goiânia!)
    1572844790,  # Gree G-Side Inverter 12k Frio
    1571729375,  # Samsung WindFree Connect 12k Frio
    1572309369,  # Samsung WindFree AI 12k Frio R-32
    # Cassete 1 Via 18.000 BTUs Inverter (Carrier, LG, Gree)
    1572796713,  # Carrier Cassete 1 Via Inverter R-32 18k Q/F
    1572069771,  # Carrier Cassete 1 Via Inverter 18k Frio
    1572755750,  # LG Cassete 1 Via Inverter 18k Q/F
    1572605741,  # Gree G-Línea Cassete 1 Via 18k Frio
    # Cassete 1 Via 22.000 / 24.000 BTUs Inverter (Carrier, Gree, LG)
    1572784877,  # Carrier Cassete 1 Via 24k Q/F R-32
    1572317430,  # Carrier Cassete 1 Via 24k Q/F
    1570761693,  # Carrier Cassete 1 Via 22k Q/F
    1571754643,  # Carrier Cassete 1 Via 22k Q/F (variação)
    1572739006,  # Gree G-Línea Cassete 1 Via 22k Frio
    1572928008,  # Gree G-Línea Cassete 1 Via 22k Frio (variação)
    1572718515,  # LG Cassete 1 Via Inverter Wi-Fi Connect 24k Q/F
)


@dataclass(frozen=True)
class LojaConfig:
    id: str
    nome: str
    base_url: str
    tipo: str  # "fisica_goiania" ou "online"
    plataforma: str  # "vtex", "dufrio", "leroy"
    cidade_loja: str
    retirada_goiania_disponivel: bool = False
    observacao: str = ""
    sales_channel: str = "1"
    termos_extras: tuple = ()
    category_paths: tuple = ()


LOJAS: List[LojaConfig] = [
    # --- Lojas com presença física em Goiânia / Região Metropolitana ---
    LojaConfig(
        id="casadopicapau",
        nome="Casa do Pica-Pau",
        base_url="https://www.casadopicapau.com.br",
        tipo="fisica_goiania",
        plataforma="vtex",
        cidade_loja="Goiânia - GO (Av. Castelo Branco)",
        retirada_goiania_disponivel=True,
        observacao="Loja física tradicional em Goiânia com Frota Própria grátis (3 dias úteis) e retirada gratuita em 1 dia útil",
        category_paths=("climatizacao/ar-condicionado",),
    ),
    LojaConfig(
        id="bomar",
        nome="Bom Ar Condicionado",
        base_url="https://www.bomarcondicionado.com.br",
        tipo="fisica_goiania",
        plataforma="bomar",
        cidade_loja="Goiânia - GO",
        retirada_goiania_disponivel=True,
        observacao="Especialista com loja física em Goiânia, 10% OFF no PIX, 10x sem juros e entrega própria em 3 dias úteis",
    ),
    LojaConfig(
        id="catral",
        nome="Catral",
        base_url="https://www.catral.com.br",
        tipo="fisica_goiania",
        plataforma="vtex",
        cidade_loja="Goiânia / Aparecida de Goiânia - GO",
        retirada_goiania_disponivel=True,
        observacao="Lojas físicas em Goiânia (Matriz) e Aparecida de Goiânia com frete grátis e retirada em 1 dia útil",
        category_paths=("ar-condicionado-e-ventilacao",),
    ),
    LojaConfig(
        id="fujioka",
        nome="Fujioka",
        base_url="https://www.fujioka.com.br",
        tipo="fisica_goiania",
        plataforma="vtex",
        cidade_loja="Goiânia - GO",
        retirada_goiania_disponivel=True,
        observacao="Rede sediada em Goiânia com lojas físicas na capital e entrega rápida na RMG",
        category_paths=("eletrodomesticos/ar-condicionado",),
    ),
    LojaConfig(
        id="dufrio",
        nome="Dufrio",
        base_url="https://www.dufrio.com.br",
        tipo="fisica_goiania",
        plataforma="dufrio",
        cidade_loja="Goiânia - GO + Online",
        retirada_goiania_disponivel=True,
        observacao="Especialista em climatização com filial física em Goiânia e cálculo exato de frete/prazo para 74911-110",
    ),
    LojaConfig(
        id="leroymerlin",
        nome="Leroy Merlin",
        base_url="https://www.leroymerlin.com.br",
        tipo="fisica_goiania",
        plataforma="leroy",
        cidade_loja="Goiânia - GO (Av. Goiás Norte)",
        retirada_goiania_disponivel=True,
        observacao="Loja física em Goiânia (região X-Region: goiania) com Clique e Retire quando disponível em estoque local",
    ),
    LojaConfig(
        id="fastshop",
        nome="Fast Shop",
        base_url="https://site.fastshop.com.br",
        tipo="fisica_goiania",
        plataforma="vtex",
        cidade_loja="Goiânia - GO (Flamboyant)",
        retirada_goiania_disponivel=True,
        observacao="Loja física no Shopping Flamboyant em Goiânia + marketplace nacional",
    ),
    # --- Especialistas em climatização e lojas oficiais online ---
    LojaConfig(
        id="adias",
        nome="A.Dias",
        base_url="https://www.adias.com.br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Online (Entrega Brasil)",
        observacao="Especialista em ar-condicionado — envia para CEP 74911-110",
    ),
    LojaConfig(
        id="poloar",
        nome="Poloar",
        base_url="https://www.poloar.com.br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Online (Entrega Brasil)",
        observacao="Especialista em climatização e linha comercial (Cassete 1 Via Carrier/LG/Gree)",
    ),
    LojaConfig(
        id="climario",
        nome="Clima Rio",
        base_url="https://www.climario.com.br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Online (Entrega Brasil)",
        observacao="Especialista em ar-condicionado residencial e comercial (inclui Carrier Connect)",
    ),
    LojaConfig(
        id="friopecas",
        nome="FrioPeças",
        base_url="https://www.friopecas.com.br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Online (Entrega Brasil)",
        observacao="Grande distribuidor de refrigeração e climatização",
    ),
    LojaConfig(
        id="webcontinental",
        nome="Webcontinental",
        base_url="https://www.webcontinental.com.br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Online (Entrega Brasil)",
        observacao="Especialista em climatização com estoque amplo das marcas",
    ),
    LojaConfig(
        id="samsung",
        nome="Samsung Oficial",
        base_url="https://shop.samsung.com/br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Loja Oficial Fabricante",
        observacao="Loja oficial Samsung Brasil com frete reduzido para Goiânia",
        category_paths=("ar-condicionado",),
    ),
    LojaConfig(
        id="midea",
        nome="Midea Oficial",
        base_url="https://www.midea.com.br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Loja Oficial Fabricante",
        observacao="Loja oficial Midea Brasil",
        category_paths=("ar-e-climatizacao",),
    ),
]

# Lojas físicas locais e grandes marketplaces com WAF/anti-bot (consulta em 1 clique pré-filtrada)
LOJAS_FISICAS_REFERENCIA_GOIANIA = [
    {
        "nome": "Mercado Livre (Full / Entrega Rápida)",
        "endereco": "Online — entrega rápida no CEP 74911-110",
        "url_9k": "https://lista.mercadolivre.com.br/ar-condicionado-split-inverter-9000-btus-frio-wifi-220v",
        "url_12k": "https://lista.mercadolivre.com.br/ar-condicionado-split-inverter-12000-btus-frio-wifi-220v",
        "url_cassete": "https://lista.mercadolivre.com.br/ar-condicionado-cassete-1-via-inverter-220v",
        "observacao": "API/site exige login ou bloqueia consultas automáticas de servidor — atalhos diretos já filtrados",
    },
    {
        "nome": "Magalu (Magazine Luiza — Lojas em Goiânia)",
        "endereco": "Online + retirada em lojas físicas de Goiânia",
        "url_9k": "https://www.magazineluiza.com.br/busca/ar+condicionado+inverter+9000+wifi+frio+220v/",
        "url_12k": "https://www.magazineluiza.com.br/busca/ar+condicionado+inverter+12000+wifi+frio+220v/",
        "url_cassete": "https://www.magazineluiza.com.br/busca/ar+condicionado+cassete+1+via+inverter/",
        "observacao": "Protegido por WAF contra robôs em nuvem — abra em 1 clique para conferir ofertas e retirada em Goiânia",
    },
    {
        "nome": "Carrefour (Hipermercado Goiânia + Online)",
        "endereco": "Av. T-9 / Goiânia - GO + Marketplace",
        "url_9k": "https://www.carrefour.com.br/busca/ar-condicionado-inverter-9000-wifi-220v",
        "url_12k": "https://www.carrefour.com.br/busca/ar-condicionado-inverter-12000-wifi-220v",
        "url_cassete": "https://www.carrefour.com.br/busca/ar-condicionado-cassete-1-via-inverter",
        "observacao": "Protegido por WAF contra consultas de servidor — atalhos diretos já filtrados",
    },
    {
        "nome": "Frigelar — Filial Goiânia",
        "endereco": "Av. T-63 / Setor Bela Vista e região — Goiânia, GO",
        "url_9k": "https://www.frigelar.com.br/ar-condicionado-split-inverter-9000-btus/c",
        "url_12k": "https://www.frigelar.com.br/ar-condicionado-split-inverter-12000-btus/c",
        "url_cassete": "https://www.frigelar.com.br/ar-condicionado-cassete/c",
        "observacao": "Possui loja física em Goiânia (retirada / balcão com negociação para pacote de 5 unidades)",
    },
    {
        "nome": "Novo Mundo — Lojas Goiânia",
        "endereco": "Múltiplas lojas em Goiânia e Aparecida de Goiânia",
        "url_9k": "https://www.novomundo.com.br/eletrodomesticos/ar-condicionado",
        "url_12k": "https://www.novomundo.com.br/eletrodomesticos/ar-condicionado",
        "url_cassete": "https://www.novomundo.com.br/busca?busca=ar+condicionado+cassete",
        "observacao": "Varejista goiana tradicional com retirada em loja",
    },
    {
        "nome": "CentralAr (Online)",
        "endereco": "Especialista nacional online — entrega no CEP 74911-110",
        "url_9k": "https://www.centralar.com.br/ar-condicionado/inverter/9000-10500-btus/c/INVERTER_9000_10500",
        "url_12k": "https://www.centralar.com.br/ar-condicionado/inverter/11500-12000-btus/c/INVERTER_11500_12000",
        "url_cassete": "https://www.centralar.com.br/ar-condicionado/cassete/1-via/c/cassete-1-via",
        "observacao": "Costuma ter excelentes preços à vista em Cassete 1 Via (inclui Carrier/LG/Gree)",
    },
    {
        "nome": "Loja Oficial Gree (Online)",
        "endereco": "Fabricante oficial Gree — entrega no CEP 74911-110",
        "url_9k": "https://loja.gree.com.br/ar-condicionado/split-inverter/9-000-btus/",
        "url_12k": "https://loja.gree.com.br/ar-condicionado/split-inverter/12-000-btus/",
        "url_cassete": "https://loja.gree.com.br/ar-condicionado/cassete/",
        "observacao": "Linha G-Top Auto, G-Diamond e Cassete 1 Via G-Línea (18k e 22k)",
    },
]
