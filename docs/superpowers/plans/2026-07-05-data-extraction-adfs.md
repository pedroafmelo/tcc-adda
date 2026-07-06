# Camada de Extração de Dados (ADFS) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construir `data_extraction/` — 4 extratores de dados brutos (Google Trends, macro BR, VIX, fluxo de investidores B3) que salvam parquet idempotente em `data/raw/{fonte}/` para alimentar um modelo de ML.

**Architecture:** Um `config.py` central (universo, termos, datas, códigos, paths, tokens) e um `utils.py` compartilhado (logging, IO parquet/csv com fallback, skip-se-existe, retry backoff+jitter). Cada extrator (`trends.py`, `macro.py`, `vix.py`, `fluxo.py`) tem funções puras de transformação (testáveis) + uma função `extrair()` de orquestração + bloco `__main__`. Rede é isolada em funções finas, mockadas nos testes.

**Tech Stack:** Python ≥3.12, uv, pandas, pyarrow, python-bcb, pytrends, yfinance, sidrapy, ipeadatapy, requests, python-dotenv, pytest.

## Global Constraints

- Python ≥ 3.12; projeto gerenciado por **uv** (deps no `pyproject.toml`, espelhadas em `data_extraction/requirements.txt`).
- Docstrings, comentários e mensagens de `logging` em **português**; identificadores em inglês, exceto campos de schema em português já especificados.
- Usar `logging`, **nunca `print`**.
- Tokens/keys só via variáveis de ambiente (`.env` + `python-dotenv`); nunca hardcoded. `.env.example` presente.
- Salvar em `data/raw/{fonte}/{nome}_{YYYY-MM-DD}.parquet` (csv como fallback), nome com data de execução.
- Idempotência: se a saída do dia já existe, **pular e logar**.
- Cada script tem `if __name__ == "__main__":` independente.
- Formato de saída **longo** (tidy).
- Endpoint do fluxo: `GET https://api.dadosdemercado.com.br/v1/investors`, header `Authorization: Bearer {token}` — path centralizado no config (revalidar manualmente).

---

## File Structure

```
data_extraction/
├── __init__.py            # marca pacote
├── config.py              # constantes + dataclass Ativo + carregar_universo()
├── utils.py               # setup_logging, caminho_saida, saida_existe, salvar_dataframe, retry_com_backoff, exceções
├── trends.py              # construir_keywords, agrupar_em_lotes, coletar_lote, para_formato_longo, extrair
├── macro.py               # sgs_para_longo, coletar_sgs, coletar_ptax, coletar_sidra, extrair
├── vix.py                 # coletar_vix, extrair
├── fluxo.py               # buscar_investidores, investidores_para_longo, extrair
├── requirements.txt
├── .env.example
└── README.md
tests/data_extraction/
├── __init__.py
├── test_config.py
├── test_utils.py
├── test_trends.py
├── test_macro.py
├── test_vix.py
└── test_fluxo.py
```

---

## Task 1: Scaffolding, dependências e config

**Files:**
- Create: `data_extraction/__init__.py`, `data_extraction/config.py`, `data_extraction/.env.example`, `tests/data_extraction/__init__.py`, `tests/data_extraction/test_config.py`
- Modify: `pyproject.toml` (adicionar deps), criar `data_extraction/requirements.txt`

**Interfaces:**
- Produces:
  - `@dataclass Ativo(ticker: str, empresa: str, termo_setorial: str)`
  - `carregar_universo(csv_path: Path | None = None) -> list[Ativo]`
  - Constantes: `GEO="BR"`, `HL="pt-BR"`, `TIMEFRAME="today 5-y"`, `MAX_KEYWORDS=5`, `DELAY_NORMAL=(10.0, 15.0)`, `RETRY_TENTATIVAS=3`, `RETRY_DELAY_INICIAL=12.0`, `DATA_INICIO="2010-01-01"`, `DATA_FIM: str` (hoje ISO), `SGS_CODES: dict[str,int]`, `SIDRA_TABLES: dict[str,str]`, `DATA_RAW: Path`, `DADOSDEMERCADO_BASE_URL`, `DADOSDEMERCADO_INVESTORS_PATH="/investors"`, `DADOSDEMERCADO_TOKEN: str|None`, `INVESTOR_FIELD_MAP: dict[str,str]`, `VIX_TICKER="^VIX"`, `TERMOS_MACRO: list[str]`, `UNIVERSO_DEFAULT: list[Ativo]`, `UNIVERSO_CSV: Path`.

- [ ] **Step 1: Adicionar dependências ao `pyproject.toml`**

Editar o array `dependencies` para incluir (mantendo os existentes):

```toml
dependencies = [
    "bs4>=0.0.2",
    "numpy>=2.5.1",
    "pandas>=3.0.3",
    "python-bcb>=0.4.0",
    "requests>=2.34.2",
    "pytrends>=4.9.2",
    "yfinance>=0.2.40",
    "sidrapy>=0.1.4",
    "ipeadatapy>=0.1.9",
    "python-dotenv>=1.0.1",
    "pyarrow>=17.0.0",
]

[dependency-groups]
dev = ["pytest>=8.0.0"]
```

- [ ] **Step 2: Instalar deps**

Run: `uv sync`
Expected: resolve e instala sem erro (se pandas 3.0/pytrends conflitarem, anotar no README; não travar o plano).

- [ ] **Step 3: Criar `data_extraction/requirements.txt`**

```
pandas>=3.0.3
numpy>=2.5.1
python-bcb>=0.4.0
requests>=2.34.2
pytrends>=4.9.2
yfinance>=0.2.40
sidrapy>=0.1.4
ipeadatapy>=0.1.9
python-dotenv>=1.0.1
pyarrow>=17.0.0
```

- [ ] **Step 4: Criar pacotes vazios**

`data_extraction/__init__.py` e `tests/data_extraction/__init__.py` com conteúdo:

```python
"""Camada de extração de dados brutos da estratégia ADFS."""
```

- [ ] **Step 5: Escrever o teste que falha (`tests/data_extraction/test_config.py`)**

```python
from pathlib import Path

from data_extraction import config


def test_universo_default_tem_cinco_ativos():
    universo = config.carregar_universo()
    tickers = [a.ticker for a in universo]
    assert tickers == ["PETR4", "VALE3", "ITUB4", "BBDC4", "ABEV3"]
    petr = universo[0]
    assert petr.empresa == "Petrobras"
    assert petr.termo_setorial == "petróleo"


def test_carregar_universo_de_csv(tmp_path: Path):
    csv = tmp_path / "univ.csv"
    csv.write_text(
        "ticker,empresa,termo_setorial\nWEGE3,WEG,motores\nMGLU3,Magalu,varejo\n",
        encoding="utf-8",
    )
    universo = config.carregar_universo(csv)
    assert [a.ticker for a in universo] == ["WEGE3", "MGLU3"]
    assert universo[1].termo_setorial == "varejo"


def test_termos_macro_e_sgs():
    assert config.TERMOS_MACRO == [
        "Selic", "inflação", "dólar", "crise", "recessão", "juros",
    ]
    assert config.SGS_CODES == {
        "selic_meta": 432, "selic_diaria": 11, "cdi": 12, "ipca": 433, "igpm": 189,
    }


def test_dadosdemercado_defaults():
    assert config.DADOSDEMERCADO_BASE_URL == "https://api.dadosdemercado.com.br/v1"
    assert config.DADOSDEMERCADO_INVESTORS_PATH == "/investors"
    assert config.INVESTOR_FIELD_MAP["foreigners"] == "estrangeiro"
    assert config.INVESTOR_FIELD_MAP["financial_institutions"] == "inst_financeira"
```

- [ ] **Step 6: Rodar o teste e ver falhar**

Run: `uv run pytest tests/data_extraction/test_config.py -v`
Expected: FAIL (`ModuleNotFoundError` / `AttributeError`).

- [ ] **Step 7: Implementar `data_extraction/config.py`**

```python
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
```

- [ ] **Step 8: Criar `data_extraction/.env.example`**

```
# Token da API dadosdemercado.com.br (fluxo de investidores).
# Solicite acesso completo por e-mail em api@dadosdemercado.com.br.
DADOSDEMERCADO_API_TOKEN=
```

- [ ] **Step 9: Rodar testes e ver passar**

Run: `uv run pytest tests/data_extraction/test_config.py -v`
Expected: PASS (4 testes).

- [ ] **Step 10: Commit**

```bash
git add pyproject.toml data_extraction/ tests/data_extraction/
git commit -m "feat: scaffolding e config da camada de extração"
```

---

## Task 2: `utils.py` (logging, IO, skip, retry)

**Files:**
- Create: `data_extraction/utils.py`, `tests/data_extraction/test_utils.py`

**Interfaces:**
- Consumes: `config.DATA_RAW`
- Produces:
  - `class ErroAutenticacao(Exception)`, `class ErroRateLimit(Exception)`
  - `setup_logging(nome: str) -> logging.Logger`
  - `caminho_saida(fonte: str, nome: str, data: date, base: Path = config.DATA_RAW) -> Path` (retorna `.parquet`)
  - `saida_existe(caminho: Path) -> Path | None` (retorna parquet, ou o `.csv` irmão, ou None)
  - `salvar_dataframe(df: pd.DataFrame, caminho: Path) -> Path` (parquet; fallback csv; retorna caminho real)
  - `retry_com_backoff(excecoes, tentativas=config.RETRY_TENTATIVAS, delay_inicial=config.RETRY_DELAY_INICIAL, fator=config.RETRY_FATOR, jitter=config.RETRY_JITTER, logger=None)` — decorator factory

- [ ] **Step 1: Escrever o teste que falha (`tests/data_extraction/test_utils.py`)**

```python
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from data_extraction import utils


def test_caminho_saida_formata_data(tmp_path: Path):
    p = utils.caminho_saida("trends", "trends", date(2026, 7, 5), base=tmp_path)
    assert p == tmp_path / "trends" / "trends_2026-07-05.parquet"


def test_salvar_e_saida_existe_parquet(tmp_path: Path):
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    destino = tmp_path / "vix" / "vix_2026-07-05.parquet"
    assert utils.saida_existe(destino) is None
    real = utils.salvar_dataframe(df, destino)
    assert real == destino
    assert utils.saida_existe(destino) == destino
    pd.testing.assert_frame_equal(pd.read_parquet(real), df)


def test_saida_existe_detecta_csv_irmao(tmp_path: Path):
    parquet = tmp_path / "macro" / "cdi_2026-07-05.parquet"
    csv = parquet.with_suffix(".csv")
    csv.parent.mkdir(parents=True)
    csv.write_text("serie,data,valor\n", encoding="utf-8")
    assert utils.saida_existe(parquet) == csv


def test_retry_reexecuta_ate_sucesso(monkeypatch):
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)
    chamadas = {"n": 0}

    @utils.retry_com_backoff((ValueError,), tentativas=3, delay_inicial=0.0, jitter=0.0)
    def instavel():
        chamadas["n"] += 1
        if chamadas["n"] < 3:
            raise ValueError("falha transitória")
        return "ok"

    assert instavel() == "ok"
    assert chamadas["n"] == 3


def test_retry_propaga_apos_esgotar(monkeypatch):
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)

    @utils.retry_com_backoff((ValueError,), tentativas=2, delay_inicial=0.0, jitter=0.0)
    def sempre_falha():
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        sempre_falha()
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `uv run pytest tests/data_extraction/test_utils.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implementar `data_extraction/utils.py`**

```python
"""Utilitários compartilhados: logging, escrita de saída (parquet/csv),
detecção idempotente de saída existente e retry com backoff + jitter."""

from __future__ import annotations

import functools
import logging
import random
import time
from datetime import date
from pathlib import Path
from typing import Callable

import pandas as pd

from data_extraction import config


class ErroAutenticacao(Exception):
    """Falha de autenticação (401/403) numa API que exige token."""


class ErroRateLimit(Exception):
    """Resposta 429 (rate limit) — elegível para retry com backoff."""


def setup_logging(nome: str) -> logging.Logger:
    """Configura e retorna um logger padronizado (nível INFO)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    return logging.getLogger(nome)


def caminho_saida(fonte: str, nome: str, data: date, base: Path = config.DATA_RAW) -> Path:
    """Monta o caminho de saída ``base/fonte/{nome}_{YYYY-MM-DD}.parquet``."""
    return base / fonte / f"{nome}_{data:%Y-%m-%d}.parquet"


def saida_existe(caminho: Path) -> Path | None:
    """Retorna o arquivo de saída existente (parquet ou csv irmão) ou None."""
    if caminho.exists():
        return caminho
    csv_irmao = caminho.with_suffix(".csv")
    if csv_irmao.exists():
        return csv_irmao
    return None


def salvar_dataframe(df: pd.DataFrame, caminho: Path) -> Path:
    """Salva ``df`` em parquet; se parquet indisponível, cai para csv.

    Cria diretórios pais. Retorna o caminho efetivamente gravado.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    try:
        df.to_parquet(caminho, index=False)
        return caminho
    except (ImportError, ValueError) as exc:  # pyarrow/fastparquet ausente
        csv_path = caminho.with_suffix(".csv")
        logging.getLogger(__name__).warning(
            "Parquet indisponível (%s); salvando CSV em %s", exc, csv_path
        )
        df.to_csv(csv_path, index=False)
        return csv_path


def retry_com_backoff(
    excecoes: tuple[type[Exception], ...],
    tentativas: int = config.RETRY_TENTATIVAS,
    delay_inicial: float = config.RETRY_DELAY_INICIAL,
    fator: float = config.RETRY_FATOR,
    jitter: float = config.RETRY_JITTER,
    logger: logging.Logger | None = None,
) -> Callable:
    """Decorator: reexecuta a função em ``excecoes`` com backoff exponencial + jitter.

    Faz no mínimo ``tentativas`` chamadas; espera ``delay_inicial`` (× ``fator`` a
    cada rodada) + um jitter aleatório em [0, ``jitter``]. Propaga a última exceção.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            log = logger or logging.getLogger(func.__module__)
            delay = delay_inicial
            ultima_exc: Exception | None = None
            for tentativa in range(1, tentativas + 1):
                try:
                    return func(*args, **kwargs)
                except excecoes as exc:
                    ultima_exc = exc
                    if tentativa == tentativas:
                        break
                    espera = delay + random.uniform(0.0, jitter)
                    log.warning(
                        "Tentativa %d/%d de %s falhou (%s); aguardando %.1fs",
                        tentativa, tentativas, func.__name__, exc, espera,
                    )
                    time.sleep(espera)
                    delay *= fator
            assert ultima_exc is not None
            raise ultima_exc

        return wrapper

    return decorator
```

- [ ] **Step 4: Rodar e ver passar**

Run: `uv run pytest tests/data_extraction/test_utils.py -v`
Expected: PASS (5 testes).

- [ ] **Step 5: Commit**

```bash
git add data_extraction/utils.py tests/data_extraction/test_utils.py
git commit -m "feat: utils compartilhados (logging, IO parquet/csv, retry)"
```

---

## Task 3: `trends.py` (Google Trends via pytrends)

**Files:**
- Create: `data_extraction/trends.py`, `tests/data_extraction/test_trends.py`

**Interfaces:**
- Consumes: `config.{UNIVERSO/carregar_universo, TERMOS_MACRO, MAX_KEYWORDS, GEO, HL, TIMEFRAME, DELAY_NORMAL, ...}`, `utils.{retry_com_backoff, salvar_dataframe, caminho_saida, saida_existe, setup_logging, ErroRateLimit}`
- Produces:
  - `construir_keywords(universo: list[config.Ativo], termos_macro: list[str]) -> list[dict]` (chaves: `termo`, `categoria`, `ticker_ativo`)
  - `agrupar_em_lotes(itens: list, tamanho: int = config.MAX_KEYWORDS) -> list[list]`
  - `para_formato_longo(df_wide: pd.DataFrame, meta: list[dict]) -> pd.DataFrame` (colunas: `termo, categoria, ticker_ativo, data, valor`)
  - `coletar_lote(pytrends, termos: list[str]) -> pd.DataFrame`
  - `extrair(data_exec: date | None = None) -> Path`

- [ ] **Step 1: Escrever o teste que falha (`tests/data_extraction/test_trends.py`)**

```python
import pandas as pd

from data_extraction import config, trends


def test_construir_keywords_gera_3_por_ativo_mais_macro():
    universo = [config.Ativo("PETR4", "Petrobras", "petróleo")]
    kws = trends.construir_keywords(universo, ["Selic", "juros"])
    assert kws[:3] == [
        {"termo": "Petrobras", "categoria": "empresa", "ticker_ativo": "PETR4"},
        {"termo": "PETR4", "categoria": "ticker", "ticker_ativo": "PETR4"},
        {"termo": "petróleo", "categoria": "setor", "ticker_ativo": "PETR4"},
    ]
    assert kws[3] == {"termo": "Selic", "categoria": "macro", "ticker_ativo": None}


def test_agrupar_em_lotes_respeita_limite():
    itens = list(range(12))
    lotes = trends.agrupar_em_lotes(itens, tamanho=5)
    assert [len(l) for l in lotes] == [5, 5, 2]


def test_para_formato_longo():
    idx = pd.to_datetime(["2021-01-03", "2021-01-10"])
    df_wide = pd.DataFrame(
        {"Petrobras": [50, 60], "Selic": [10, 20], "isPartial": [False, False]},
        index=idx,
    )
    df_wide.index.name = "date"
    meta = [
        {"termo": "Petrobras", "categoria": "empresa", "ticker_ativo": "PETR4"},
        {"termo": "Selic", "categoria": "macro", "ticker_ativo": None},
    ]
    longo = trends.para_formato_longo(df_wide, meta)
    assert list(longo.columns) == ["termo", "categoria", "ticker_ativo", "data", "valor"]
    assert "isPartial" not in longo["termo"].values
    petr = longo[(longo["termo"] == "Petrobras") & (longo["data"] == pd.Timestamp("2021-01-10"))]
    assert petr["valor"].iloc[0] == 60
    assert petr["categoria"].iloc[0] == "empresa"
    assert petr["ticker_ativo"].iloc[0] == "PETR4"
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `uv run pytest tests/data_extraction/test_trends.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implementar `data_extraction/trends.py`**

```python
"""Extração de Google Trends via pytrends.

IMPORTANTE — escala relativa: os valores 0–100 do Google Trends são relativos à
janela temporal e ao CONJUNTO de termos da requisição. Como respeitamos o limite
de 5 keywords por chamada fazendo batching, cada lote é escalado de forma
independente; portanto valores de lotes diferentes NÃO são diretamente
comparáveis sem normalização adicional (ex.: termo-âncora comum) feita na etapa
de features.
"""

from __future__ import annotations

import random
import time
from datetime import date
from pathlib import Path

import pandas as pd
from pytrends.request import TrendReq

from data_extraction import config, utils

logger = utils.setup_logging(__name__)


def construir_keywords(universo: list[config.Ativo], termos_macro: list[str]) -> list[dict]:
    """Monta a lista de termos: empresa/ticker/setor por ativo + termos macro."""
    kws: list[dict] = []
    for ativo in universo:
        kws.append({"termo": ativo.empresa, "categoria": "empresa", "ticker_ativo": ativo.ticker})
        kws.append({"termo": ativo.ticker, "categoria": "ticker", "ticker_ativo": ativo.ticker})
        kws.append({"termo": ativo.termo_setorial, "categoria": "setor", "ticker_ativo": ativo.ticker})
    for termo in termos_macro:
        kws.append({"termo": termo, "categoria": "macro", "ticker_ativo": None})
    return kws


def agrupar_em_lotes(itens: list, tamanho: int = config.MAX_KEYWORDS) -> list[list]:
    """Quebra ``itens`` em lotes de no máximo ``tamanho`` (limite do pytrends)."""
    return [itens[i : i + tamanho] for i in range(0, len(itens), tamanho)]


def para_formato_longo(df_wide: pd.DataFrame, meta: list[dict]) -> pd.DataFrame:
    """Converte o interest_over_time (wide) em formato longo com metadados."""
    df = df_wide.drop(columns=["isPartial"], errors="ignore").reset_index()
    df = df.rename(columns={df.columns[0]: "data"})
    longo = df.melt(id_vars="data", var_name="termo", value_name="valor")
    meta_df = pd.DataFrame(meta)
    longo = longo.merge(meta_df, on="termo", how="left")
    return longo[["termo", "categoria", "ticker_ativo", "data", "valor"]]


@utils.retry_com_backoff((utils.ErroRateLimit,), logger=logger)
def coletar_lote(pytrends: TrendReq, termos: list[str]) -> pd.DataFrame:
    """Coleta um lote de até 5 termos; converte 429 em ErroRateLimit (retry)."""
    try:
        pytrends.build_payload(termos, geo=config.GEO, timeframe=config.TIMEFRAME)
        return pytrends.interest_over_time()
    except Exception as exc:  # pytrends encapsula 429 em TooManyRequestsError
        if "429" in str(exc) or "TooManyRequests" in type(exc).__name__:
            raise utils.ErroRateLimit(str(exc)) from exc
        raise


def _caminho_cache(termo: str, data_exec: date) -> Path:
    """Caminho de cache por termo + data de extração."""
    seguro = "".join(c if c.isalnum() else "_" for c in termo)
    return config.DATA_RAW / "trends" / "_cache" / f"{seguro}_{data_exec:%Y-%m-%d}.parquet"


def extrair(data_exec: date | None = None) -> Path:
    """Executa a extração completa do Google Trends para o universo + macro.

    Faz batching (≤5 termos), delay de 10–15s entre requisições, retry em 429 e
    cache por termo/dia. Salva o resultado longo em data/raw/trends/.
    """
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("trends", "trends", data_exec)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração de trends.", existente)
        return existente

    universo = config.carregar_universo()
    keywords = construir_keywords(universo, config.TERMOS_MACRO)
    pytrends = TrendReq(hl=config.HL, tz=180)

    partes: list[pd.DataFrame] = []
    for lote in agrupar_em_lotes(keywords):
        termos = [k["termo"] for k in lote]
        cache = _caminho_cache("__".join(termos), data_exec)
        if utils.saida_existe(cache) is not None:
            logger.info("Lote em cache (%s); pulando.", termos)
            partes.append(pd.read_parquet(utils.saida_existe(cache)))
            continue
        logger.info("Coletando lote: %s", termos)
        df_wide = coletar_lote(pytrends, termos)
        if df_wide.empty:
            logger.warning("Lote vazio (sem volume suficiente?): %s", termos)
            continue
        longo = para_formato_longo(df_wide, lote)
        utils.salvar_dataframe(longo, cache)
        partes.append(longo)
        espera = random.uniform(*config.DELAY_NORMAL)
        logger.info("Aguardando %.1fs antes do próximo lote (rate limit).", espera)
        time.sleep(espera)

    if not partes:
        logger.warning("Nenhum dado de trends coletado.")
        resultado = pd.DataFrame(columns=["termo", "categoria", "ticker_ativo", "data", "valor"])
    else:
        resultado = pd.concat(partes, ignore_index=True)
    real = utils.salvar_dataframe(resultado, destino)
    logger.info("Trends salvo em %s (%d linhas).", real, len(resultado))
    return real


if __name__ == "__main__":
    extrair()
```

- [ ] **Step 4: Rodar e ver passar**

Run: `uv run pytest tests/data_extraction/test_trends.py -v`
Expected: PASS (3 testes).

- [ ] **Step 5: Commit**

```bash
git add data_extraction/trends.py tests/data_extraction/test_trends.py
git commit -m "feat: extração Google Trends (pytrends) com batching, retry e cache"
```

---

## Task 4: `macro.py` (BCB SGS + PTAX + SIDRA)

**Files:**
- Create: `data_extraction/macro.py`, `tests/data_extraction/test_macro.py`

**Interfaces:**
- Consumes: `config.{SGS_CODES, SIDRA_TABLES, DATA_INICIO, DATA_FIM}`, `utils.*`
- Produces:
  - `sgs_para_longo(nome: str, df: pd.DataFrame) -> pd.DataFrame` (colunas `serie, data, valor`)
  - `coletar_sgs(codigos: dict[str,int], inicio: str, fim: str) -> dict[str, pd.DataFrame]`
  - `coletar_ptax(inicio: str, fim: str) -> pd.DataFrame` (long: `serie, data, valor`)
  - `coletar_sidra() -> dict[str, pd.DataFrame]` (opcional; `{}` se indisponível)
  - `extrair(data_exec: date | None = None) -> list[Path]`

- [ ] **Step 1: Escrever o teste que falha (`tests/data_extraction/test_macro.py`)**

```python
import pandas as pd

from data_extraction import macro


def test_sgs_para_longo():
    idx = pd.to_datetime(["2010-01-01", "2010-02-01"])
    df = pd.DataFrame({"cdi": [0.5, 0.6]}, index=idx)
    df.index.name = "Date"
    longo = macro.sgs_para_longo("cdi", df)
    assert list(longo.columns) == ["serie", "data", "valor"]
    assert longo["serie"].unique().tolist() == ["cdi"]
    assert longo["valor"].tolist() == [0.5, 0.6]
    assert longo["data"].tolist() == list(idx)


def test_coletar_sgs_usa_sgs_get(monkeypatch):
    chamado = {}

    def fake_get(codigos, start=None, end=None):
        chamado["codigos"] = codigos
        idx = pd.to_datetime(["2010-01-01"])
        return pd.DataFrame({list(codigos)[0]: [1.0]}, index=idx)

    monkeypatch.setattr(macro.sgs, "get", fake_get)
    out = macro.coletar_sgs({"cdi": 12}, "2010-01-01", "2010-02-01")
    assert chamado["codigos"] == {"cdi": 12}
    assert "cdi" in out
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `uv run pytest tests/data_extraction/test_macro.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implementar `data_extraction/macro.py`**

```python
"""Extração de dados macro do Brasil via python-bcb (SGS + câmbio/PTAX) e,
opcionalmente, sidrapy (IPCA detalhado, PIB). Saída em formato longo por série."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from bcb import currency, sgs

from data_extraction import config, utils

logger = utils.setup_logging(__name__)


def sgs_para_longo(nome: str, df: pd.DataFrame) -> pd.DataFrame:
    """Converte um DataFrame do SGS (índice de datas, 1 coluna) em formato longo."""
    out = df.reset_index()
    out.columns = ["data", "valor"]
    out.insert(0, "serie", nome)
    return out[["serie", "data", "valor"]]


def coletar_sgs(codigos: dict[str, int], inicio: str, fim: str) -> dict[str, pd.DataFrame]:
    """Coleta cada série SGS individualmente (isola falhas por série)."""
    resultados: dict[str, pd.DataFrame] = {}
    for nome, codigo in codigos.items():
        try:
            df = sgs.get({nome: codigo}, start=inicio, end=fim)
            resultados[nome] = sgs_para_longo(nome, df)
            logger.info("SGS %s (código %d): %d pontos.", nome, codigo, len(df))
        except Exception as exc:  # série indisponível não deve derrubar as demais
            logger.error("Falha ao coletar SGS %s (código %d): %s", nome, codigo, exc)
    return resultados


def coletar_ptax(inicio: str, fim: str) -> pd.DataFrame:
    """Coleta o câmbio USD/BRL (PTAX) via bcb.currency; retorna formato longo."""
    df = currency.get("USD", start=inicio, end=fim)
    return sgs_para_longo("usd_brl_ptax", df)


def coletar_sidra() -> dict[str, pd.DataFrame]:
    """Coleta IPCA detalhado e PIB via sidrapy (opcional).

    Se sidrapy não estiver instalado ou falhar, loga aviso e retorna {}.
    """
    try:
        import sidrapy
    except ImportError:
        logger.warning("sidrapy não instalado; pulando SIDRA.")
        return {}

    resultados: dict[str, pd.DataFrame] = {}
    for nome, tabela in config.SIDRA_TABLES.items():
        try:
            bruto = sidrapy.get_table(
                table_code=tabela, territorial_level="1", ibge_territorial_code="all", period="all"
            )
            resultados[nome] = bruto
            logger.info("SIDRA %s (tabela %s): %d linhas.", nome, tabela, len(bruto))
        except Exception as exc:
            logger.error("Falha ao coletar SIDRA %s (tabela %s): %s", nome, tabela, exc)
    return resultados


def extrair(data_exec: date | None = None) -> list[Path]:
    """Extrai todas as séries macro; salva um arquivo por série. Idempotente."""
    data_exec = data_exec or date.today()
    salvos: list[Path] = []

    series_longas = coletar_sgs(config.SGS_CODES, config.DATA_INICIO, config.DATA_FIM)
    try:
        series_longas["usd_brl_ptax"] = coletar_ptax(config.DATA_INICIO, config.DATA_FIM)
    except Exception as exc:
        logger.error("Falha ao coletar PTAX: %s", exc)

    for nome, df in series_longas.items():
        destino = utils.caminho_saida("macro", nome, data_exec)
        if utils.saida_existe(destino) is not None:
            logger.info("Série %s já existe; pulando.", nome)
            salvos.append(utils.saida_existe(destino))
            continue
        salvos.append(utils.salvar_dataframe(df, destino))

    for nome, df in coletar_sidra().items():
        destino = utils.caminho_saida("macro", f"sidra_{nome}", data_exec)
        if utils.saida_existe(destino) is not None:
            logger.info("SIDRA %s já existe; pulando.", nome)
            salvos.append(utils.saida_existe(destino))
            continue
        salvos.append(utils.salvar_dataframe(df, destino))

    logger.info("Macro: %d arquivos salvos/verificados.", len(salvos))
    return salvos


if __name__ == "__main__":
    extrair()
```

- [ ] **Step 4: Rodar e ver passar**

Run: `uv run pytest tests/data_extraction/test_macro.py -v`
Expected: PASS (2 testes).

- [ ] **Step 5: Commit**

```bash
git add data_extraction/macro.py tests/data_extraction/test_macro.py
git commit -m "feat: extração macro BR (BCB SGS + PTAX + SIDRA opcional)"
```

---

## Task 5: `vix.py` (yfinance)

**Files:**
- Create: `data_extraction/vix.py`, `tests/data_extraction/test_vix.py`

**Interfaces:**
- Consumes: `config.VIX_TICKER`, `utils.*`
- Produces:
  - `coletar_vix(ticker: str = config.VIX_TICKER) -> pd.DataFrame` (colunas `data, open, high, low, close`)
  - `extrair(data_exec: date | None = None) -> Path`

- [ ] **Step 1: Escrever o teste que falha (`tests/data_extraction/test_vix.py`)**

```python
import pandas as pd

from data_extraction import vix


def test_coletar_vix_renomeia_colunas(monkeypatch):
    idx = pd.to_datetime(["1990-01-02", "1990-01-03"])
    bruto = pd.DataFrame(
        {"Open": [17.2, 18.0], "High": [18.0, 19.0], "Low": [17.0, 17.5],
         "Close": [17.5, 18.5], "Adj Close": [17.5, 18.5], "Volume": [0, 0]},
        index=idx,
    )
    bruto.index.name = "Date"
    monkeypatch.setattr(vix.yf, "download", lambda *a, **k: bruto)
    df = vix.coletar_vix("^VIX")
    assert list(df.columns) == ["data", "open", "high", "low", "close"]
    assert df["close"].tolist() == [17.5, 18.5]
    assert df["data"].tolist() == list(idx)


def test_coletar_vix_lida_com_multiindex(monkeypatch):
    idx = pd.to_datetime(["1990-01-02"])
    cols = pd.MultiIndex.from_product([["Open", "High", "Low", "Close"], ["^VIX"]])
    bruto = pd.DataFrame([[17.2, 18.0, 17.0, 17.5]], index=idx, columns=cols)
    bruto.index.name = "Date"
    monkeypatch.setattr(vix.yf, "download", lambda *a, **k: bruto)
    df = vix.coletar_vix("^VIX")
    assert list(df.columns) == ["data", "open", "high", "low", "close"]
    assert df["open"].iloc[0] == 17.2
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `uv run pytest tests/data_extraction/test_vix.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implementar `data_extraction/vix.py`**

```python
"""Extração do VIX (CBOE Volatility Index) via yfinance.

Propósito: o VIX é proxy de aversão a risco global. Mercados emergentes como o
Brasil tendem a ser sensíveis a picos do VIX, então ele entra como feature
complementar de REGIME (risk-on / risk-off) para o modelo."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

from data_extraction import config, utils

logger = utils.setup_logging(__name__)


def coletar_vix(ticker: str = config.VIX_TICKER) -> pd.DataFrame:
    """Baixa o histórico diário do VIX desde o máximo disponível.

    Retorna colunas ``data, open, high, low, close``. Lida com o caso em que o
    yfinance devolve colunas MultiIndex (ticker no segundo nível).
    """
    bruto = yf.download(ticker, period="max", interval="1d", auto_adjust=False, progress=False)
    if isinstance(bruto.columns, pd.MultiIndex):
        bruto.columns = bruto.columns.get_level_values(0)
    df = bruto.reset_index()[["Date", "Open", "High", "Low", "Close"]]
    df.columns = ["data", "open", "high", "low", "close"]
    return df


def extrair(data_exec: date | None = None) -> Path:
    """Extrai o histórico do VIX e salva em data/raw/vix/. Idempotente."""
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("vix", "vix", data_exec)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração do VIX.", existente)
        return existente

    df = coletar_vix()
    real = utils.salvar_dataframe(df, destino)
    logger.info("VIX salvo em %s (%d pregões).", real, len(df))
    return real


if __name__ == "__main__":
    extrair()
```

- [ ] **Step 4: Rodar e ver passar**

Run: `uv run pytest tests/data_extraction/test_vix.py -v`
Expected: PASS (2 testes).

- [ ] **Step 5: Commit**

```bash
git add data_extraction/vix.py tests/data_extraction/test_vix.py
git commit -m "feat: extração do VIX via yfinance"
```

---

## Task 6: `fluxo.py` (dadosdemercado /v1/investors)

**Files:**
- Create: `data_extraction/fluxo.py`, `tests/data_extraction/test_fluxo.py`

**Interfaces:**
- Consumes: `config.{DADOSDEMERCADO_BASE_URL, DADOSDEMERCADO_INVESTORS_PATH, DADOSDEMERCADO_TOKEN, INVESTOR_FIELD_MAP, DATA_INICIO}`, `utils.{retry_com_backoff, ErroAutenticacao, ErroRateLimit, ...}`
- Produces:
  - `buscar_investidores(token: str, base_url: str = ..., path: str = ...) -> list[dict]`
  - `investidores_para_longo(registros: list[dict], field_map: dict[str,str] = config.INVESTOR_FIELD_MAP) -> pd.DataFrame` (colunas `categoria_investidor, data, saldo_financeiro, tipo_mercado`)
  - `extrair(data_exec: date | None = None) -> Path`

- [ ] **Step 1: Escrever o teste que falha (`tests/data_extraction/test_fluxo.py`)**

```python
import pandas as pd
import pytest

from data_extraction import config, fluxo, utils


class FakeResp:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or []

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_investidores_para_longo_mapeia_categorias():
    registros = [
        {"date": "2010-01-04", "foreigners": 100.0, "institutional": -50.0,
         "individuals": 10.0, "financial_institutions": 5.0, "other": 1.0,
         "companies": 2.0, "clubs": 3.0},
    ]
    df = fluxo.investidores_para_longo(registros)
    assert list(df.columns) == ["categoria_investidor", "data", "saldo_financeiro", "tipo_mercado"]
    est = df[df["categoria_investidor"] == "estrangeiro"]
    assert est["saldo_financeiro"].iloc[0] == 100.0
    assert est["tipo_mercado"].isna().all()
    assert set(df["categoria_investidor"]) == set(config.INVESTOR_FIELD_MAP.values())
    assert df["data"].iloc[0] == pd.Timestamp("2010-01-04")


def test_buscar_investidores_401_gera_erro_auth(monkeypatch):
    monkeypatch.setattr(fluxo.requests, "get", lambda *a, **k: FakeResp(401))
    with pytest.raises(utils.ErroAutenticacao, match="DADOSDEMERCADO_API_TOKEN"):
        fluxo.buscar_investidores("token_ruim")


def test_buscar_investidores_429_gera_rate_limit(monkeypatch):
    # desabilita sleep para o retry não demorar; 429 sempre -> ErroRateLimit ao esgotar
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)
    monkeypatch.setattr(fluxo.requests, "get", lambda *a, **k: FakeResp(429))
    with pytest.raises(utils.ErroRateLimit):
        fluxo.buscar_investidores("token_ok")


def test_buscar_investidores_sucesso(monkeypatch):
    payload = [{"date": "2010-01-04", "foreigners": 1.0}]
    monkeypatch.setattr(fluxo.requests, "get", lambda *a, **k: FakeResp(200, payload))
    assert fluxo.buscar_investidores("token_ok") == payload
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `uv run pytest tests/data_extraction/test_fluxo.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implementar `data_extraction/fluxo.py`**

```python
"""Extração do fluxo de investidores na B3 via API dadosdemercado.com.br.

ENDPOINT (validado na doc oficial em 2026-07-05, mas REVALIDAR MANUALMENTE):

    GET https://api.dadosdemercado.com.br/v1/investors
    Header: Authorization: Bearer {token}

Não recebe parâmetros: retorna o histórico completo (wide, um registro por data
com 7 categorias). O path fica centralizado em config.DADOSDEMERCADO_INVESTORS_PATH
para troca trivial. Alternativa documentada: "/bolsa/investidores-estrangeiros".
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import requests

from data_extraction import config, utils

logger = utils.setup_logging(__name__)


@utils.retry_com_backoff((utils.ErroRateLimit,), logger=logger)
def buscar_investidores(
    token: str,
    base_url: str = config.DADOSDEMERCADO_BASE_URL,
    path: str = config.DADOSDEMERCADO_INVESTORS_PATH,
) -> list[dict]:
    """Chama GET {base_url}{path} com Bearer token e retorna a lista de registros.

    Levanta ErroAutenticacao em 401/403 e ErroRateLimit em 429 (com retry).
    """
    url = f"{base_url}{path}"
    resp = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    if resp.status_code in (401, 403):
        raise utils.ErroAutenticacao(
            "Autenticação falhou (%d). Configure DADOSDEMERCADO_API_TOKEN no .env "
            "(solicite acesso em api@dadosdemercado.com.br)." % resp.status_code
        )
    if resp.status_code == 429:
        raise utils.ErroRateLimit("429 rate limit no endpoint de investidores.")
    resp.raise_for_status()
    return resp.json()


def investidores_para_longo(
    registros: list[dict], field_map: dict[str, str] = config.INVESTOR_FIELD_MAP
) -> pd.DataFrame:
    """Converte os registros wide da API em formato longo por categoria.

    Schema: categoria_investidor | data | saldo_financeiro | tipo_mercado.
    tipo_mercado fica nulo (endpoint não tem quebra por tipo de mercado).
    """
    linhas: list[dict] = []
    for reg in registros:
        for campo, categoria in field_map.items():
            linhas.append(
                {
                    "categoria_investidor": categoria,
                    "data": reg.get("date"),
                    "saldo_financeiro": reg.get(campo),
                    "tipo_mercado": None,
                }
            )
    df = pd.DataFrame(
        linhas, columns=["categoria_investidor", "data", "saldo_financeiro", "tipo_mercado"]
    )
    df["data"] = pd.to_datetime(df["data"])
    return df


def extrair(data_exec: date | None = None) -> Path:
    """Extrai o fluxo de investidores e salva em data/raw/fluxo/. Idempotente."""
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("fluxo", "fluxo_investidores", data_exec)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração do fluxo.", existente)
        return existente

    token = config.DADOSDEMERCADO_TOKEN
    if not token:
        raise utils.ErroAutenticacao(
            "DADOSDEMERCADO_API_TOKEN ausente. Copie .env.example para .env e "
            "preencha o token (solicite em api@dadosdemercado.com.br)."
        )

    registros = buscar_investidores(token)
    df = investidores_para_longo(registros)
    # filtro client-side pelo início configurado (endpoint retorna tudo)
    df = df[df["data"] >= pd.Timestamp(config.DATA_INICIO)]
    real = utils.salvar_dataframe(df, destino)
    logger.info("Fluxo salvo em %s (%d linhas).", real, len(df))
    return real


if __name__ == "__main__":
    extrair()
```

- [ ] **Step 4: Rodar e ver passar**

Run: `uv run pytest tests/data_extraction/test_fluxo.py -v`
Expected: PASS (4 testes).

- [ ] **Step 5: Commit**

```bash
git add data_extraction/fluxo.py tests/data_extraction/test_fluxo.py
git commit -m "feat: extração do fluxo de investidores (dadosdemercado /v1/investors)"
```

---

## Task 7: README + suíte completa

**Files:**
- Create: `data_extraction/README.md`

**Interfaces:** nenhuma nova.

- [ ] **Step 1: Rodar a suíte inteira**

Run: `uv run pytest tests/data_extraction/ -v`
Expected: PASS (todos os testes das tarefas 1–6).

- [ ] **Step 2: Escrever `data_extraction/README.md`**

````markdown
# Camada de extração de dados — ADFS

Scripts de extração de dados brutos para a estratégia ADFS (universo Ibovespa).
Cada script roda de forma independente e salva parquet em `data/raw/{fonte}/`.

## Instalação

Projeto gerenciado por **uv** (Python ≥ 3.12):

```bash
uv sync
```

Alternativa com pip:

```bash
pip install -r data_extraction/requirements.txt
```

## Tokens (.env)

Copie o exemplo e preencha:

```bash
cp data_extraction/.env.example .env
```

| Variável                   | Usada por  | Como obter                                            |
|----------------------------|------------|-------------------------------------------------------|
| `DADOSDEMERCADO_API_TOKEN` | `fluxo.py` | Solicite por e-mail em `api@dadosdemercado.com.br`    |

## Como rodar cada script

```bash
uv run python -m data_extraction.trends   # Google Trends (pytrends)
uv run python -m data_extraction.macro    # Macro BR (BCB SGS + PTAX + SIDRA)
uv run python -m data_extraction.vix      # VIX (yfinance)
uv run python -m data_extraction.fluxo    # Fluxo de investidores (dadosdemercado)
```

Saída: `data/raw/{trends,macro,vix,fluxo}/{nome}_{YYYY-MM-DD}.parquet`. Se o
arquivo do dia já existe, o script **pula e loga** (re-executável sem duplicar).

## ⚠️ Aviso: endpoint do fluxo precisa de validação manual

O `fluxo.py` usa `GET /v1/investors`, confirmado na documentação oficial em
2026-07-05 (`https://www.dadosdemercado.com.br/api/docs/bolsa/investidores-estrangeiros`),
mas **não foi testado ao vivo** (requer token). **Revalide manualmente** contra
a doc antes de confiar nos dados. O path está centralizado em
`config.DADOSDEMERCADO_INVESTORS_PATH` — se mudar, altere só ali. Alternativa
documentada: `/bolsa/investidores-estrangeiros`.

## Notas

- **Google Trends:** a escala 0–100 é relativa à janela e ao conjunto de termos
  por requisição. O batching (≤5 termos) faz cada lote ser escalado
  independentemente → lotes diferentes não são comparáveis sem normalização.
  pytrends é um repo arquivado e sujeito a 429/CAPTCHA; há retry com backoff.
- **Deps bleeding-edge:** o projeto fixa `pandas>=3.0.3`/`numpy>=2.5.1`; se
  pytrends/yfinance apresentarem atrito, ajuste as versões.
- **ipeadatapy** está nas deps como hook opcional (nenhuma série específica
  configurada por padrão).
````

- [ ] **Step 3: Commit**

```bash
git add data_extraction/README.md
git commit -m "docs: README da camada de extração (instalação, tokens, execução, avisos)"
```

---

## Self-Review (preenchido)

**1. Spec coverage:**
- Estrutura/deps/idioma/utils → Task 1–2. ✔
- Trends (batching ≤5, delay 10–15s, retry 429, cache, formato longo, docstring escala) → Task 3. ✔
- Macro (SGS 432/11/12/433/189, PTAX, SIDRA opcional, ipeadatapy hook, `serie|data|valor`) → Task 4 + README (ipeadatapy). ✔
- VIX (^VIX, diário desde máximo, `data|open|high|low|close`, comentário de propósito) → Task 5. ✔
- Fluxo (`GET /v1/investors`, 7 categorias, `categoria_investidor|data|saldo_financeiro|tipo_mercado`, 401/403, 429) → Task 6. ✔
- requirements.txt/.env.example/README com aviso do endpoint → Tasks 1, 6, 7. ✔
- Idempotência + `__main__` em cada script → presente em cada `extrair()`/bloco main. ✔

**2. Placeholder scan:** sem TBD/TODO; todo passo tem código real.

**3. Type consistency:** `utils.ErroRateLimit`/`ErroAutenticacao`, `caminho_saida`, `saida_existe`, `salvar_dataframe`, `retry_com_backoff` usados com as mesmas assinaturas em trends/macro/vix/fluxo. Colunas de saída batem com o spec em cada módulo.