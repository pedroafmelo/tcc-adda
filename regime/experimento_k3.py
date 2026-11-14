"""Experimento (não oficial): K=3 + candidatas novas (dispersão do Ibovespa
e volatilidade móvel de 6 meses das variações) -- testa se um 3o estado
consegue separar "estresse global" (VIX) de "estresse doméstico" (dispersão)
sem precisar de um jump_penalty baixo o suficiente pra virar ruído (ver
regime/resultados/experimento_dispersao_ibov.md). NÃO sobrescreve os
resultados oficiais. Ver .claude/etapa_4_status.md."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from mega_brain import painel as painel_mod
from regime import dados, sjm

RESULTADOS = Path(__file__).resolve().parent / "resultados"

N_COMPONENTS = 3
JANELA_VOL_MOVEL = 6


def montar_serie_estendida(panel: pd.DataFrame) -> pd.DataFrame:
    serie_base = dados.extrair_serie_mercado(panel)
    dispersao = dados.calcular_dispersao_ibov(panel)

    # as variações mês a mês já existentes (não os níveis vix/ipca) +
    # dispersao_ibov entram também suavizadas (vol móvel de 6 meses).
    candidatas_vol_movel = [
        serie_base["delta_cdi"],
        serie_base["retorno_usd_brl"],
        serie_base["delta_trends_crise"],
        dispersao,
    ]
    vols_moveis = [dados.calcular_volatilidade_movel(s, janela=JANELA_VOL_MOVEL) for s in candidatas_vol_movel]

    serie = serie_base.join(dispersao, how="left")
    for vol in vols_moveis:
        serie = serie.join(vol, how="left")
    return serie.dropna()


def rodar_experimento() -> dict:
    panel = painel_mod.construir_painel()
    serie = montar_serie_estendida(panel)
    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"]

    grade = sjm.escolher_hiperparametros(treino_proc, retorno_treino, n_components=N_COMPONENTS)

    RESULTADOS.mkdir(exist_ok=True)
    grade.to_csv(RESULTADOS / "experimento_k3_grid.csv", index=False)

    return {"colunas": list(serie.columns), "grade": grade}


if __name__ == "__main__":
    resultado = rodar_experimento()
    print("colunas:", resultado["colunas"])
    print()
    print(resultado["grade"].head(15).to_string())
