# Spec — Camada de extração de dados (ADFS)

**Data:** 2026-07-05
**Autor:** pedroafmelo (+ Claude)
**Status:** Aprovado para plano de implementação

## Objetivo

Construir a camada de **extração de dados brutos** (`data_extraction/`) da
estratégia quantitativa **ADFS (Attention-Driven Feature Synthesis)** para o
universo Ibovespa (Desafio Quant AI 2026 — Itaú Asset).

O alvo é montar um **conjunto de dados bruto, possivelmente estático (tirado uma
vez)**, que depois alimentará a engenharia de features e o treino de um **modelo
de aprendizagem de máquina**. Portanto:

- **No escopo:** baixar dados crus das 4 fontes que dependem de API/biblioteca e
  salvá-los de forma reprodutível e re-executável em `data/raw/{fonte}/`.
- **Fora do escopo:** preço/volume e fundamentos (já resolvidos via Economática);
  montagem de painel, alinhamento de frequências, cálculo de features e treino do
  modelo (etapas posteriores).

## Fontes e bibliotecas

| Módulo      | Fonte                              | Biblioteca / API                         |
|-------------|------------------------------------|------------------------------------------|
| `trends.py` | Google Trends (atenção)            | `pytrends`                               |
| `macro.py`  | Macro Brasil                       | `python-bcb`, `sidrapy`, `ipeadatapy`    |
| `vix.py`    | VIX (aversão a risco global)       | `yfinance`                               |
| `fluxo.py`  | Fluxo de investidores na B3        | API REST `dadosdemercado.com.br`         |

## Decisões de arquitetura

1. **Localização:** pasta `data_extraction/` na **raiz** do repositório.
2. **Dependências:** o repo é gerenciado por **uv**. As novas libs entram no
   `pyproject.toml` (fonte da verdade, `uv sync`) e são **espelhadas** em
   `data_extraction/requirements.txt` para portabilidade/pip. Python ≥ 3.12.
3. **Idioma do código:** docstrings, comentários e mensagens de `logging` em
   **português**; identificadores em inglês, exceto os campos de schema em
   português já especificados (`termo`, `saldo_financeiro`, etc.).
4. **Módulo compartilhado `utils.py`** (adição à lista original de 5 arquivos)
   para concentrar preocupações transversais e evitar duplicação nos 4
   extratores:
   - `setup_logging(nome)` — configura `logging` padronizado.
   - `caminho_saida(fonte, nome, data)` → `data/raw/{fonte}/{nome}_{YYYY-MM-DD}.parquet`.
   - `salvar_dataframe(df, caminho)` — grava **parquet** (via `pyarrow`); se
     indisponível, cai para **csv** e loga o fallback. Retorna o caminho real.
   - `saida_existe(caminho)` — verifica se já existe saída do dia (parquet **ou**
     csv) para suportar skip idempotente.
   - `retry_com_backoff(...)` — decorator com backoff exponencial + jitter,
     mínimo 3 tentativas, delay inicial configurável; reexecuta em 429 e erros de
     rede transitórios.
5. **Idempotência:** cada extração checa `saida_existe` para o dia/combinação;
   se já existe, **pula e loga**. Toda coleta tem `if __name__ == "__main__":`
   independente.
6. **Formato de saída:** **longo** (long/tidy), fácil de pivotar depois. Parquet
   por padrão (recarga rápida no pandas), csv como fallback.

## Estrutura de arquivos

```
data_extraction/
├── config.py          # universo, termos, datas, códigos SGS, paths, tokens (dotenv)
├── utils.py           # logging, IO parquet/csv, skip-se-existe, retry backoff+jitter
├── trends.py          # pytrends
├── macro.py           # python-bcb (sgs + ptax) + sidrapy (opcional) + ipeadatapy (hook opcional)
├── vix.py             # yfinance
├── fluxo.py           # dadosdemercado GET /v1/investors
├── requirements.txt
├── .env.example       # DADOSDEMERCADO_API_TOKEN=
└── README.md
```

## `config.py`

- Carrega `.env` via `python-dotenv`.
- **Universo de ativos** (estrutura fácil de expandir p/ Ibovespa completo via
  CSV opcional; se o CSV não existir, usa a lista inline):

  | ticker | empresa    | termo_setorial    |
  |--------|------------|-------------------|
  | PETR4  | Petrobras  | petróleo          |
  | VALE3  | Vale       | minério de ferro  |
  | ITUB4  | Itaú       | banco             |
  | BBDC4  | Bradesco   | banco             |
  | ABEV3  | Ambev      | bebidas           |

- **Termos macro:** Selic, inflação, dólar, crise, recessão, juros.
- **Parâmetros pytrends:** `geo='BR'`, `hl='pt-BR'`, `timeframe='today 5-y'`,
  `MAX_KEYWORDS=5`, `DELAY_NORMAL=(10, 15)` s, config de retry.
- **Range de datas:** `DATA_INICIO='2010-01-01'`, `DATA_FIM=hoje` (parametrizável).
- **Códigos SGS:** `{'selic_meta':432, 'selic_diaria':11, 'cdi':12, 'ipca':433, 'igpm':189}`.
- **Tabelas SIDRA (opcional):** IPCA `1419`, PIB `7060`.
- **Paths de saída:** `DATA_RAW = data/raw/`; subpastas por fonte.
- **Tokens:** `DADOSDEMERCADO_API_TOKEN` (via env).
- **dadosdemercado:** `BASE_URL='https://api.dadosdemercado.com.br/v1'`,
  `INVESTORS_PATH='/investors'` (**default validado na doc; centralizado para
  troca trivial — ver seção fluxo.py**), mapeamento campo→categoria.
- **VIX:** `VIX_TICKER='^VIX'`.

## `trends.py`

- Monta a lista de keywords: para cada ativo, 3 categorias — **empresa**,
  **ticker**, **setor** (com `ticker_ativo` preenchido); mais os **termos macro**
  (`categoria='macro'`, `ticker_ativo=None`).
- **Batching automático** em grupos de ≤ 5 keywords (limite do pytrends).
- Para cada batch: `build_payload(geo='BR', hl='pt-BR', timeframe='today 5-y')`
  (frequência semanal, janela 5 anos) → `interest_over_time()`.
- **Delay normal de 10–15 s entre requisições** (não só nos retries).
- **Retry com backoff exponencial + jitter** em 429 (≥ 3 tentativas, delay
  inicial 10–15 s), via `utils.retry_com_backoff`.
- **Cache local por termo + data de extração:** subpasta de cache; termos já
  baixados hoje são pulados (não rebaixa o que já foi coletado).
- **Schema de saída (longo):** `termo | categoria | ticker_ativo | data | valor`.
  Salvo em `data/raw/trends/trends_{data}.parquet`.
- **Docstring obrigatória:** a escala 0–100 do Google Trends é **relativa à janela
  e ao conjunto de termos da requisição**; batches diferentes (cada ≤ 5 termos)
  são escalados independentemente e **não são diretamente comparáveis** sem
  normalização adicional.

## `macro.py`

- **python-bcb (`sgs`):** códigos 432, 11, 12, 433, 189, com `start=DATA_INICIO`.
- **python-bcb (câmbio):** USD/BRL PTAX via `currency.get('USD', ...)` (alternativa
  documentada: classe `PTAX`).
- **sidrapy (opcional):** IPCA `1419` e PIB `7060`, protegido por
  `try/except ImportError`; se indisponível/falhar, **loga aviso e pula**.
- **ipeadatapy:** dependência incluída, com **hook opcional** claramente marcado
  (sem inventar séries — nenhuma série específica foi pedida).
- **Schema de saída (longo), um arquivo por fonte/série:** `serie | data | valor`.
- Skip idempotente por dia.

## `vix.py`

- `yfinance` baixa `^VIX`, histórico **diário desde o máximo disponível**
  (idealmente desde 1990).
- **Colunas:** `data | open | high | low | close`.
- **Comentário de propósito:** proxy de aversão a risco global; mercados
  emergentes como o Brasil tendem a ser sensíveis a picos do VIX (feature de
  regime complementar).
- Salvo em `data/raw/vix/vix_{data}.parquet`; skip idempotente.

## `fluxo.py`

**Endpoint validado na documentação oficial (2026-07-05):**

```
GET https://api.dadosdemercado.com.br/v1/investors
Header: Authorization: Bearer {token}
```

- **Sem parâmetros de query** — a chamada retorna o **histórico completo** de uma
  vez (filtro por `DATA_INICIO` feito no cliente).
- **Resposta (formato wide), um registro por data, com 7 categorias:** `date`,
  `foreigners`, `institutional`, `individuals`, `financial_institutions`,
  `other`, `companies`, `clubs`.
- **Mapeamento p/ categorias em português:** `foreigners→estrangeiro`,
  `institutional→institucional`, `individuals→pessoa_fisica`,
  `financial_institutions→inst_financeira`, `other→outros`,
  `companies→empresas`, `clubs→clubes`.
- **Schema de saída (longo):**
  `categoria_investidor | data | saldo_financeiro | tipo_mercado`. Este endpoint
  **não** tem quebra por tipo de mercado → `tipo_mercado` fica **nulo** (coluna
  mantida por compatibilidade de schema).
- **Erros de auth (401/403):** mensagem clara orientando configurar
  `DADOSDEMERCADO_API_TOKEN` no `.env`.
- **429:** retry/backoff via `utils.retry_com_backoff`.
- **Incerteza sinalizada:** apesar de validado na doc, o `INVESTORS_PATH` fica
  **centralizado no `config.py`** para troca trivial, e o README destaca que o
  endpoint deve ser **revalidado manualmente** contra a doc oficial (não foi
  possível testar ao vivo sem token). Caminho alternativo documentado:
  `/bolsa/investidores-estrangeiros`.

## Entregáveis auxiliares

- **`requirements.txt`:** `pytrends`, `yfinance`, `python-bcb`, `sidrapy`,
  `ipeadatapy`, `pandas`, `numpy`, `requests`, `python-dotenv`, `pyarrow`
  (versões fixadas). Espelha o que entra no `pyproject.toml`.
- **`.env.example`:** `DADOSDEMERCADO_API_TOKEN=`.
- **`README.md`:** instalar deps (`uv sync` ou `pip install -r`), configurar
  tokens (`.env`), rodar cada script isoladamente, com **aviso em destaque** de
  que o endpoint do `fluxo.py` precisa de validação manual contra a doc oficial e
  de que o token completo é solicitado por e-mail em `api@dadosdemercado.com.br`.

## Caveats (documentar, não "resolver")

- **pytrends** é um repositório arquivado (abr/2025), sujeito a 429/CAPTCHA; a
  escala 0–100 é relativa por batch (ver acima).
- O `pyproject.toml` fixa `pandas>=3.0.3` / `numpy>=2.5.1` (bleeding-edge);
  bibliotecas arquivadas como pytrends podem ter atrito — sinalizar no README em
  vez de forçar pins especulativos.
- **Fluxo estrangeiro:** divulgação com defasagem e mudança metodológica da B3 em
  2025 (revisão desde 2018) — possíveis quebras de série.
- **Comparabilidade Trends:** batches independentes não são comparáveis sem
  normalização adicional na etapa de features.

## Critérios de sucesso

- Cada um dos 5 scripts roda isoladamente via `python -m data_extraction.<mod>` /
  `if __name__ == "__main__"`, gera saída em `data/raw/{fonte}/` e é idempotente
  (segunda execução no mesmo dia pula e loga).
- Tokens só via env; `.env.example` presente; nada hardcoded.
- README permite a um terceiro instalar, configurar e rodar cada fonte.