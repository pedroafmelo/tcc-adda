"""Tempo da coleta do Google Trends por amostra de termos (2026-11-23).

A coleta completa são 345 buscas na SerpApi (uma por termo: 168 tickers, 141 empresas, 30
setores, 6 macro), com uma pausa sorteada entre 2 e 4 s entre elas. Em vez de gastar as 345,
cronometra 10 termos: os 5 com menos meses zerados e os 5 com mais (o nível do Trends não diz
o que é mais buscado, porque cada termo é dividido pelo próprio pico; zero = busca baixa
demais), no snapshot oficial. Mesma chamada da coleta (`SerpApiProvider.coletar_lote`),
mesmo período que o `adda update-data` usaria hoje; nada é gravado em `data/raw`.
Estimativa da coleta completa = 345 × tempo médio por busca + 344 × 3 s de pausa média.
Grava `trends_amostra.jsonl`. Gasta 10 buscas da cota da SerpApi.
Uso (da raiz): uv run python -m analises.tempos_etapas.trends_amostra"""

from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path

import pandas as pd

from data_extraction import config, trends

AQUI = Path(__file__).resolve().parent
SNAPSHOT = config.DATA_RAW / "trends" / "trends_2026-11-21.parquet"
SAIDA = AQUI / "trends_amostra.jsonl"
N_CADA = 5


def amostra() -> pd.DataFrame:
    t = pd.read_parquet(SNAPSHOT)
    zeros = t.assign(zero=t["valor"] == 0).groupby(["termo", "categoria"])["zero"].mean().sort_values().reset_index()
    return pd.concat([zeros.head(N_CADA).assign(grupo="mais buscados"), zeros.tail(N_CADA).assign(grupo="menos buscados")])


def rodar() -> None:
    config.TIMEFRAME = f"{config.DATA_INICIO} {date.today():%Y-%m-01}"  # como o update-data
    provider = trends.criar_provider()
    assert isinstance(provider, trends.SerpApiProvider), "TRENDS_PROVIDER=serpapi no .env"
    for linha in amostra().itertuples():
        t0 = time.perf_counter()
        resposta = provider.coletar_lote([linha.termo])
        segundos = round(time.perf_counter() - t0, 2)
        registro = {"termo": linha.termo, "categoria": linha.categoria, "grupo": linha.grupo,
                    "fracao_zeros_snapshot": round(float(linha.zero), 3), "segundos": segundos,
                    "meses_devolvidos": len(resposta), "timeframe": config.TIMEFRAME}
        with SAIDA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        print(registro, flush=True)
        time.sleep(3)  # mesma pausa média da coleta, para não estourar o limite de taxa


if __name__ == "__main__":
    rodar()
