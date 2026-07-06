"""Configuração central da camada de extração: universo, termos, datas,
códigos de série, paths de saída e tokens (carregados de variáveis de ambiente)."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- Paths -----------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent
DATA_RAW = RAIZ / "data" / "raw"
UNIVERSO_CSV = Path(__file__).resolve().parent / "universo_ibovespa.csv"


# --- Universo de ativos ----------------------------------------------------
@dataclass(frozen=True)
class Ativo:
    """Ativo do universo com os termos de busca associados."""

    ticker: str
    empresa: str
    termo_setorial: str


UNIVERSO_DEFAULT: list[Ativo] = [
    Ativo("PETR4", "Petrobras", "petróleo"),
    Ativo("VALE3", "Vale", "minério de ferro"),
    Ativo("ITUB4", "Itaú", "banco"),
    Ativo("BBDC4", "Bradesco", "banco"),
    Ativo("ABEV3", "Ambev", "bebidas"),
]


def carregar_universo(csv_path: Path | None = None) -> list[Ativo]:
    """Carrega o universo de ativos de um CSV (colunas ticker,empresa,termo_setorial).

    Se ``csv_path`` for None usa ``UNIVERSO_CSV``; se o arquivo não existir,
    retorna ``UNIVERSO_DEFAULT``. Facilita expandir para o Ibovespa completo.
    """
    caminho = csv_path or UNIVERSO_CSV
    if not caminho.exists():
        return list(UNIVERSO_DEFAULT)
    with caminho.open(encoding="utf-8") as fh:
        leitor = csv.DictReader(fh)
        return [
            Ativo(l["ticker"].strip(), l["empresa"].strip(), l["termo_setorial"].strip())
            for l in leitor
        ]


# --- Termos macro ----------------------------------------------------------
TERMOS_MACRO: list[str] = ["Selic", "inflação", "dólar", "crise", "recessão", "juros"]

# --- Google Trends ---------------------------------------------------------
GEO = "BR"
HL = "pt-BR"
TIMEFRAME = "today 5-y"          # janela de 5 anos, frequência semanal
MAX_KEYWORDS = 5                 # limite do pytrends por requisição
DELAY_NORMAL = (10.0, 15.0)      # segundos entre requisições normais (min, max)

# --- Retry (compartilhado) -------------------------------------------------
RETRY_TENTATIVAS = 3
RETRY_DELAY_INICIAL = 12.0
RETRY_FATOR = 2.0
RETRY_JITTER = 3.0

# --- Datas -----------------------------------------------------------------
DATA_INICIO = "2010-01-01"
DATA_FIM = date.today().isoformat()

# --- Macro (BCB SGS + SIDRA) ----------------------------------------------
SGS_CODES: dict[str, int] = {
    "selic_meta": 432,
    "selic_diaria": 11,
    "cdi": 12,
    "ipca": 433,
    "igpm": 189,
}
SIDRA_TABLES: dict[str, str] = {"ipca_detalhado": "1419", "pib": "7060"}

# --- VIX -------------------------------------------------------------------
VIX_TICKER = "^VIX"

# --- dadosdemercado --------------------------------------------------------
DADOSDEMERCADO_BASE_URL = "https://api.dadosdemercado.com.br/v1"
# Endpoint validado na doc oficial (2026-07-05): GET /v1/investors, sem params.
# Centralizado aqui para troca trivial; revalidar manualmente. Alternativa
# documentada: "/bolsa/investidores-estrangeiros".
DADOSDEMERCADO_INVESTORS_PATH = "/investors"
DADOSDEMERCADO_TOKEN = os.getenv("DADOSDEMERCADO_API_TOKEN")

# Mapeia os campos wide da API -> categorias em português (schema de saída).
INVESTOR_FIELD_MAP: dict[str, str] = {
    "foreigners": "estrangeiro",
    "institutional": "institucional",
    "individuals": "pessoa_fisica",
    "financial_institutions": "inst_financeira",
    "other": "outros",
    "companies": "empresas",
    "clubs": "clubes",
}
