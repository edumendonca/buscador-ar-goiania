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

MARCAS_PERMITIDAS = ("Gree", "LG", "Midea", "Samsung")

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
    "cassete-1-via-18000",
    "cassete-1-via-24000",
    "cassete-1-via-22000",
    "cassete-inverter-18000",
    "cassete-inverter-24000",
]


@dataclass(frozen=True)
class LojaConfig:
    id: str
    nome: str
    base_url: str
    tipo: str  # "fisica_goiania" ou "online"
    plataforma: str  # "vtex" ou "gree_oficial"
    cidade_loja: str
    retirada_goiania_disponivel: bool = False
    observacao: str = ""
    sales_channel: str = "1"
    termos_extras: tuple = ()
    category_paths: tuple = ()


LOJAS: List[LojaConfig] = [
    # --- Lojas com presença física em Goiânia / Região Metropolitana ---
    LojaConfig(
        id="catral",
        nome="Catral",
        base_url="https://www.catral.com.br",
        tipo="fisica_goiania",
        plataforma="vtex",
        cidade_loja="Goiânia / Aparecida de Goiânia - GO",
        retirada_goiania_disponivel=True,
        observacao="Lojas físicas em Goiânia (Matriz) e Aparecida de Goiânia com retirada gratuita",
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
        observacao="Especialista em climatização e linha comercial (Cassete 1 Via)",
    ),
    LojaConfig(
        id="climario",
        nome="Clima Rio",
        base_url="https://www.climario.com.br",
        tipo="online",
        plataforma="vtex",
        cidade_loja="Online (Entrega Brasil)",
        observacao="Especialista em ar-condicionado residencial e comercial",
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
        observacao="Especialista em climatização com estoque amplo das 4 marcas",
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

# Links de consulta rápida em lojas físicas em Goiânia que não expõem API aberta de frete
LOJAS_FISICAS_REFERENCIA_GOIANIA = [
    {
        "nome": "Frigelar — Filial Goiânia",
        "endereco": "Av. T-63 / Setor Bela Vista e região — Goiânia, GO",
        "url_9k": "https://www.frigelar.com.br/ar-condicionado-split-inverter-9000-btus/c",
        "url_12k": "https://www.frigelar.com.br/ar-condicionado-split-inverter-12000-btus/c",
        "url_cassete": "https://www.frigelar.com.br/ar-condicionado-cassete/c",
        "observacao": "Possui loja física em Goiânia (retirada / balcão com negociação para pacote de 5 unidades)",
    },
    {
        "nome": "Dufrio — Filial Goiânia",
        "endereco": "Goiânia - GO (Av. Goiás / Região Central)",
        "url_9k": "https://www.dufrio.com.br/ar-condicionado/split-inverter",
        "url_12k": "https://www.dufrio.com.br/ar-condicionado/split-inverter",
        "url_cassete": "https://www.dufrio.com.br/ar-condicionado/cassete",
        "observacao": "Filial física em Goiânia especializada em refrigeração e linha Cassete",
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
        "nome": "Leroy Merlin — Goiânia",
        "endereco": "Rodovia BR-153, Km 503 — Goiânia, GO",
        "url_9k": "https://www.leroymerlin.com.br/ar-condicionado-inverter",
        "url_12k": "https://www.leroymerlin.com.br/ar-condicionado-inverter",
        "url_cassete": "https://www.leroymerlin.com.br/ar-condicionado-cassete",
        "observacao": "Loja física em Goiânia com opção Clique e Retire",
    },
    {
        "nome": "CentralAr (Online)",
        "endereco": "Especialista nacional online — entrega no CEP 74911-110",
        "url_9k": "https://www.centralar.com.br/ar-condicionado/inverter/9000-10500-btus/c/INVERTER_9000_10500",
        "url_12k": "https://www.centralar.com.br/ar-condicionado/inverter/11500-12000-btus/c/INVERTER_11500_12000",
        "url_cassete": "https://www.centralar.com.br/ar-condicionado/cassete/1-via/c/cassete-1-via",
        "observacao": "Costuma ter excelentes preços à vista em Cassete 1 Via e Splits",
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
