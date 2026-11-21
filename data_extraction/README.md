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
| `SERPAPI_KEY`              | `trends.py` | Conta em `serpapi.com` (com `TRENDS_PROVIDER=serpapi`) |
| `DATABASE_URL`             | `fatores.py` | URL do Postgres do projeto fatores_brasil              |

## Como rodar cada script

```bash
uv run python -m data_extraction.trends   # Google Trends (pytrends)
uv run python -m data_extraction.macro    # Macro BR (BCB SGS + PTAX + SIDRA)
uv run python -m data_extraction.vix      # VIX (yfinance)
uv run python -m data_extraction.fatores  # Fatores de risco próprios (Postgres do fatores_brasil)
uv run python -m data_extraction.economatica  # Snapshot único: CSVs da Economática -> parquet
```

Saída: `data/raw/{trends,macro,vix,fatores}/{nome}_{YYYY-MM-DD}.parquet`. Se o
arquivo do dia já existe, o script **pula e loga** (re-executável sem duplicar).

## Notas

- **Google Trends:** a escala 0–100 é relativa à janela e ao conjunto de termos
  por requisição. O batching (≤5 termos) faz cada lote ser escalado
  independentemente → lotes diferentes não são comparáveis sem normalização.
  pytrends é um repo arquivado e sujeito a 429/CAPTCHA; há retry com backoff.
- **Deps bleeding-edge:** o projeto fixa `pandas>=3.0.3`/`numpy>=2.5.1`; se
  pytrends/yfinance apresentarem atrito, ajuste as versões.
- **ipeadatapy** está nas deps como hook opcional (nenhuma série específica
  configurada por padrão).
