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
        "endereco": "Av. Anhanguera, 7150 — Setor dos Funcionários, Goiânia - GO (a 50 m da Bom Ar)",
        "url_9k": "https://www.frigelar.com.br/ar-condicionado-split-inverter-9000-btus/c",
        "url_12k": "https://www.frigelar.com.br/ar-condicionado-split-inverter-12000-btus/c",
        "url_cassete": "https://www.frigelar.com.br/ar-condicionado-cassete/c",
        "observacao": "Loja física ao lado da Bom Ar (retirada / balcão com negociação para pacote de 5 unidades)",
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

# Metadados verificados das lojas físicas em Goiânia/RMG para o Guia de Visita Presencial
ENDERECOS_LOJAS_GOIANIA = {
    "dufrio": {
        "endereco": "Av. Independência, 3314 — Setor Leste Vila Nova, Goiânia - GO",
        "telefone": "(62) 3999-5300",
        "horario": "Seg a Sex: 08h–18h",
        "maps_url": "https://www.google.com/maps/search/?api=1&query=Dufrio+Avenida+Independencia+3314+Goiania",
        "destaque_visita": "Menor combo de loja única com Cassete 18k (Carrier) · negocie retirada no balcão sem frete",
    },
    "bomar": {
        "endereco": "Av. Anhanguera, 7096 — Setor dos Funcionários, Goiânia - GO",
        "telefone": "(62) 3093-0772",
        "horario": "Seg a Sex: 08h–18h",
        "maps_url": "https://www.google.com/maps/search/?api=1&query=Bom+Ar+Condicionado+Avenida+Anhanguera+7096+Goiania",
        "destaque_visita": "Estoque real com retirada em 30 min · 10x s/ juros · a 50 m da Frigelar e 5 min da Catral",
    },
    "catral": {
        "endereco": "Rua 246, 450 — Setor Coimbra, Goiânia - GO",
        "telefone": "(62) 4008-7000",
        "horario": "Seg a Qua: 08h–18h · Qui: 08h–14h · Sáb: 08h–13h",
        "maps_url": "https://www.google.com/maps/search/?api=1&query=Catral+Rua+246+450+Setor+Coimbra+Goiania",
        "destaque_visita": "Pacote 100% Gree (G-Top + G-Línea) · 10x s/ juros · Frete grátis ou retira em 1 dia útil",
    },
    "casadopicapau": {
        "endereco": "Av. Castelo Branco, 3621 — Rodoviário, Goiânia (e filial Av. Independência, Aparecida)",
        "telefone": "0800 321 4321",
        "horario": "Seg a Qua: 08h–18h · Qui: 08h–12h",
        "maps_url": "https://www.google.com/maps/search/?api=1&query=Casa+do+Pica-Pau+Avenida+Castelo+Branco+3621+Goiania",
        "destaque_visita": "Imbatível nos 4 Splits (frete grátis / retira 1 dia útil) · Cassete 1 Via bem mais caro lá",
    },
    "fujioka": {
        "endereco": "Lojas em Goiânia e Aparecida de Goiânia (CD local)",
        "telefone": "(62) 3238-8000",
        "horario": "Horário comercial / shoppings",
        "maps_url": "https://www.google.com/maps/search/?api=1&query=Fujioka+Goiania",
        "destaque_visita": "Menor preço absoluto no Split 9k (Gree G-Top frete grátis), mas sem Split 12k e Cassete 24k",
    },
    "leroymerlin": {
        "endereco": "Av. Goiás Norte — Goiânia - GO",
        "telefone": "4020-5376",
        "horario": "Seg a Sáb: 08h–21h · Dom: 09h–19h",
        "maps_url": "https://www.google.com/maps/search/?api=1&query=Leroy+Merlin+Goiania",
        "destaque_visita": "Retirada rápida em loja quando disponível, mas estoque limitado de Split 9k e Cassete 1 Via",
    },
}

# Benchmark manual verificado dos Top 2 modelos mais baratos por categoria nos marketplaces com anti-bot
# (valores indicativos de anúncio sem frete calculado para o CEP 74911-110; atualizados manualmente)
BENCHMARK_MARKETPLACES_DATA = "29/12/2026"
BENCHMARK_MARKETPLACES = {
    ("split_9k", "gree_gtop"): {
        "mercadolivre": {
            "preco_txt": "R$ 1.972 no PIX",
            "detalhe": "Via Frigelar (R$ 2.144 parc.) — confira frete p/ CEP",
            "url": "https://lista.mercadolivre.com.br/ar-condicionado-gree-g-top-9000",
            "destaque": True,
        },
        "magalu": {
            "preco_txt": "~R$ 2.502 no PIX",
            "detalhe": "6% OFF de R$ 2.662 em 10x (Frigelar / Pica-Pau)",
            "url": "https://www.magazineluiza.com.br/ar-condicionado-split-inverter-9000-btus-gree-g-top-auto-connection-high-wall-so-frio-gwc09atb-d6dna1a-i-gwc09atb-d6dna1a-o-220v/p/kd7a838b2h/ar/aciv/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "~R$ 2.174 parc.",
            "detalhe": "10x R$ 217,37 no Cartão Carrefour (+ frete)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-split-hw-g-top-auto-inverter-wi-fi-gree-9-000-btus-so-frio-220v-331822822",
            "destaque": False,
        },
    },
    ("split_9k", "midea_airvolution"): {
        "mercadolivre": {
            "preco_txt": "R$ 2.118",
            "detalhe": "Via Leveros (+ frete; evitar versão Lite sem Wi-Fi)",
            "url": "https://lista.mercadolivre.com.br/midea-airvolution",
            "destaque": False,
        },
        "magalu": {
            "preco_txt": "R$ 2.104 em 10x",
            "detalhe": "Via Dufrio / FrioPeças (+ frete; checar PIX)",
            "url": "https://www.magazineluiza.com.br/ar-condicionado-split-midea-inverter-ai-airvolution-9000-btu-h-frio-42efvcb09m5-220-volts/p/ja764c6bh2/ar/aciv/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "~R$ 2.283",
            "detalhe": "Anúncio 3P (+ frete)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-split-midea-ai-airvolution-9000-btu-r32-frio-42efvcb09m5-branco-220v-340431882",
            "destaque": False,
        },
    },
    ("split_12k", "midea_airvolution"): {
        "mercadolivre": {
            "preco_txt": "Consultar anúncio",
            "detalhe": "Via Webcontinental / Volix (confirmar frete CEP)",
            "url": "https://www.mercadolivre.com.br/ar-condicionado-split-12000-btus-ai-airvolution-frio-midea-branco/p/MLB66987790",
            "destaque": False,
        },
        "magalu": {
            "preco_txt": "~R$ 2.493–2.574 PIX",
            "detalhe": "R$ 2.710–2.862 em 10x (Dufrio / FrioPeças + frete)",
            "url": "https://www.magazineluiza.com.br/ar-condicionado-split-inverter-12000-btus-midea-ai-airvolution-frio-42efvcb12m5-220v/p/fah0khah1e/ar/aciv/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "~R$ 2.249 parc.",
            "detalhe": "10x R$ 224,90 Cartão Carrefour (+ frete)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-split-inverter-midea-ai-airvolution-12000-btus-frio-220v-38tavcb12m5-340602923",
            "destaque": False,
        },
    },
    ("split_12k", "gree_gside"): {
        "mercadolivre": {
            "preco_txt": "R$ 2.299",
            "detalhe": "Via Clima Rio (38% OFF) — checar frete p/ CEP!",
            "url": "https://www.mercadolivre.com.br/ar-condicionado-split-g-side-gree-12000-btus-frio-220v/p/MLB74326849",
            "destaque": True,
        },
        "magalu": {
            "preco_txt": "R$ 2.572 no PIX",
            "detalhe": "Via Denteck (10% OFF + frete; Dufrio R$ 2.970)",
            "url": "https://www.magazineluiza.com.br/busca/gree+12000+btus+g+side/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "~R$ 3.136 parc.",
            "detalhe": "10x R$ 313,56 Cartão Carrefour (+ frete)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-split-hi-wall-inverter-gree-g-side-12000-btuh-frio-gwc12atcxb-d6dna3c-220-volts-340003700",
            "destaque": False,
        },
    },
    ("cassete_18k", "carrier_cassete"): {
        "mercadolivre": {
            "preco_txt": "R$ 5.938",
            "detalhe": "Via Denteck (+ frete; mais caro que direto)",
            "url": "https://www.mercadolivre.com.br/cassete-1-via-18000-btu-inverter-carrier-frio-220v/up/MLBU5544949754",
            "destaque": False,
        },
        "magalu": {
            "preco_txt": "R$ 5.999 no PIX",
            "detalhe": "Via Denteck / Continental Center (+ frete)",
            "url": "https://www.magazineluiza.com.br/ar-condicionado-split-cassete-1-via-carrier-18000-btus-frio-inverter-220v-r32-38tvcf18515mc/p/cjej2k4098/ar/arca/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "Consultar anúncio",
            "detalhe": "Vendido por parceiros 3P (+ frete)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-18000-btus-split-cassete-1-via-inverter-carrier-frio-40kvqof18c5-220v-340176767",
            "destaque": False,
        },
    },
    ("cassete_18k", "gree_glinea"): {
        "mercadolivre": {
            "preco_txt": "Consultar anúncio",
            "detalhe": "Via FrioPeças / CentralAr (+ frete)",
            "url": "https://www.mercadolivre.com.br/ar-condicionado-split-cassete-1-via-inverter-r-32-g-linea-gree-18000-btus-frio/p/MLB59894965",
            "destaque": False,
        },
        "magalu": {
            "preco_txt": "R$ 6.190 no PIX",
            "detalhe": "Via FrioPeças (+ frete ~R$ 355)",
            "url": "https://www.magazineluiza.com.br/ar-condicionado-split-cassete-1-via-inverter-gree-g-linea-18-000-btus-r-32-so-frio-220v-monofasico/p/ga477akhdj/ar/arca/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "~R$ 5.462–5.916",
            "detalhe": "10x no Cartão Carrefour (+ frete — checar estoque!)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-cassete-via-inverter-gree-000-btuh-frio-monofasico-gkcda-ddnaa-0-volts-336833460",
            "destaque": True,
        },
    },
    ("cassete_24k", "gree_glinea"): {
        "mercadolivre": {
            "preco_txt": "R$ 8.729",
            "detalhe": "Via CentralAr (bem acima da FrioPeças e Bom Ar)",
            "url": "https://www.mercadolivre.com.br/ar-condicionado-cassete-gree-inverter-1-via-22000-btus-frio-r-32/p/MLB60861144",
            "destaque": False,
        },
        "magalu": {
            "preco_txt": "R$ 7.188 no PIX",
            "detalhe": "Mesmo anúncio da FrioPeças (+ frete)",
            "url": "https://www.magazineluiza.com.br/busca/ar+condicionado+gree+22000+btus/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "~R$ 7.274 parc.",
            "detalhe": "10x R$ 727,41 Cartão Carrefour (+ frete)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-split-cassete-1-via-g-linea-inverter-gree-22000-btus-fr-220v-mono-gkc22da-d6dna1ai-338145218",
            "destaque": False,
        },
    },
    ("cassete_24k", "carrier_cassete"): {
        "mercadolivre": {
            "preco_txt": "Consultar anúncio",
            "detalhe": "Anúncios 1 Via 24k (+ frete)",
            "url": "https://www.mercadolivre.com.br/ar-condicionado-k7-1-via-carrier-24000-btu-fr-inv-r32/p/MLB75079331",
            "destaque": False,
        },
        "magalu": {
            "preco_txt": "R$ 8.459–8.531 PIX",
            "detalhe": "Via Denteck / Continental (+ frete)",
            "url": "https://www.magazineluiza.com.br/ar-condicionado-split-cassete-1-via-carrier-24000-btus-frio-inverter-220v-r32-38tvcf24515mc/p/cac72j3ehg/ar/arca/",
            "destaque": False,
        },
        "carrefour": {
            "preco_txt": "Consultar anúncio",
            "detalhe": "Anúncios 3P (+ frete)",
            "url": "https://www.carrefour.com.br/produto/ar-condicionado-split-cassete-1-via-inverter-carrier-24000-btuh-frio-monofasico-40kvqof24c5-220-volts-339807745",
            "destaque": False,
        },
    },
}
