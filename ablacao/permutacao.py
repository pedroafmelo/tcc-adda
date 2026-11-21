"""Permutações que destroem a informação de atenção (Google Trends) no painel,
mantendo a distribuição de cada coluna -- base das ablações por permutação.

- Por ativo: em cada mês, os trios (empresa, ticker, setor) trocam de dono entre
  as ações que têm os três preenchidos; quem não tinha dado continua sem.
- Macro: a ordem dos meses das colunas trends_macro_* é embaralhada, com a mesma
  permutação para todas (o valor continua igual para todos os ativos no mês)."""

from __future__ import annotations

import numpy as np
import pandas as pd

POR_ATIVO = ["trends_empresa", "trends_ticker", "trends_setor"]
PREFIXO_MACRO = "trends_macro_"


def permutar_atencao_por_ativo(panel: pd.DataFrame, semente: int) -> pd.DataFrame:
    rng = np.random.default_rng(semente)
    resultado = panel.copy()
    valores = panel[POR_ATIVO]
    completos = valores.notna().all(axis=1)
    for _, linhas in completos[completos].groupby(level="data").groups.items():
        ordem = rng.permutation(len(linhas))
        resultado.loc[linhas, POR_ATIVO] = valores.loc[linhas].to_numpy()[ordem]
    return resultado


def permutar_atencao_macro(panel: pd.DataFrame, semente: int) -> pd.DataFrame:
    rng = np.random.default_rng(semente)
    resultado = panel.copy()
    colunas = [c for c in panel.columns if c.startswith(PREFIXO_MACRO)]
    por_mes = panel[colunas].groupby(level="data").first()
    ordem = rng.permutation(len(por_mes))
    embaralhado = pd.DataFrame(por_mes.to_numpy()[ordem], index=por_mes.index, columns=colunas)
    resultado[colunas] = embaralhado.reindex(panel.index.get_level_values("data")).to_numpy()
    return resultado
