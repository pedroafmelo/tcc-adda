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

# --- Datas -----------------------------------------------------------------
DATA_INICIO = "2010-01-01"
DATA_FIM = date.today().isoformat()

# --- Google Trends ---------------------------------------------------------
GEO = "BR"
HL = "pt-BR"
# Janela FIXA do snapshot do artigo (> 5 anos -> Google Trends devolve frequência
# mensal). O Trends normaliza cada termo pelo pico da janela pedida: mudar o fim
# da janela reescala o histórico inteiro e invalida o cache (chave = termo +
# janela). Só mude isso de propósito, sabendo que todos os termos serão recoletados.
TIMEFRAME = f"{DATA_INICIO} 2026-07-01"
MAX_KEYWORDS = 5                 # limite do pytrends por requisição
DELAY_NORMAL = (20.0, 40.0)      # segundos entre requisições reais (min, max)
# Ajustes do cliente pytrends p/ reduzir 429 (lib arquivada; o Google limita
# agressivamente). NÃO usamos os retries internos do pytrends: com urllib3 2.x
# eles quebram (o kwarg `method_whitelist` do urllib3 foi removido). O retry
# fica por conta do nosso retry_com_backoff. timeout=(connect, read).
TRENDS_TIMEOUT = (10, 30)
TRENDS_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)
# Provider de coleta: "pytrends" (grátis, sujeito a 429) ou "serpapi"
# (engine google_trends do SerpApi; confiável, tier grátis 100 buscas/mês).
TRENDS_PROVIDER = os.getenv("TRENDS_PROVIDER", "pytrends")
# Categorias de termo a coletar. Termos idênticos são deduplicados (ex.: o setor
# "banco" é buscado uma vez só, não uma por banco). Remova "ticker"/"setor" p/
# economizar quota.
TRENDS_CATEGORIAS: tuple[str, ...] = ("empresa", "ticker", "setor", "macro")
# Após N lotes falhando em sequência (quota esgotada/bloqueio), o run para com
# aviso; o cache retoma numa próxima execução (troque a SERPAPI_KEY p/ +quota).
TRENDS_MAX_FALHAS_CONSECUTIVAS = 3
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
# Endpoint público do Fatores Brasil (fatores de elaboração própria, metodologia NEFIN):
# CSV largo (data + 6 fatores), série inteira, atualizado toda semana. Sem chave.
FATORES_URL = "https://fatoresbrasil-production.up.railway.app/fatores/download"
SERPAPI_URL = "https://serpapi.com/search.json"
# 429 do SerpApi costuma ser quota (não recupera esperando) -> retry curto.
SERPAPI_RETRY_TENTATIVAS = 2
SERPAPI_RETRY_DELAY = 5.0
# SerpApi tolera requisições bem mais rápidas que o Google direto.
SERPAPI_DELAY = (2.0, 4.0)  # segundos entre requisições reais

# --- Retry (compartilhado) -------------------------------------------------
# 429 do Google costuma soft-blockar por minutos; backoff inicial generoso.
RETRY_TENTATIVAS = 4
RETRY_DELAY_INICIAL = 60.0
RETRY_FATOR = 2.0
RETRY_JITTER = 5.0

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
