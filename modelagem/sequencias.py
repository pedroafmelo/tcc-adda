"""Passo 6 da Etapa 3: janelas deslizantes (ativo, T meses) -> alvo no mês T,
pra alimentar LSTM/GRU. Cada sequência cobre `lookback` meses consecutivos de
UM ativo; o alvo é y no último mês da janela -- mesma convenção de índice dos
modelos tabulares (X.loc[t] prevê y.loc[t], que já É o retorno excedente do
mês SEGUINTE, calculado em mega_brain/runner.py::calcular_retorno_futuro).

Simplificação deliberada (ver .claude/etapa_3_status.md): ativos com menos de
`lookback` meses de histórico são descartados -- sem padding. Dado que o
painel real tem ~198 meses por ativo, isso só perde os primeiros `lookback`
meses de cada ativo, não uma fração relevante da amostra.

Gaps isolados de UM mês dentro do histórico (ex: normalizacao cross-sectional
de mega_brain/contract.py devolve NaN pro mês inteiro quando o desvio padrão
daquele mês é exatamente zero -- achado real na Etapa 5, meses "mortos" de
calendário de balanço) são tolerados via forward-fill (só usa valor passado,
sem look-ahead) -- só descarta a janela se, mesmo depois do ffill, sobrar
algum NaN (ex: começo da história do ativo, sem valor anterior pra repetir)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def construir_sequencias(
    X: pd.DataFrame, y: pd.Series, lookback: int
) -> tuple[np.ndarray, np.ndarray, pd.MultiIndex]:
    """Devolve (sequencias, alvos, indice): sequencias tem shape
    (n_sequencias, lookback, n_features); indice é (ativo, data) do último
    mês de cada janela -- o mesmo rótulo usado pelos modelos tabulares."""
    sequencias: list[np.ndarray] = []
    alvos: list[float] = []
    rotulos: list[tuple] = []

    for ativo in X.index.get_level_values("ativo").unique():
        X_ativo = X.xs(ativo, level="ativo").sort_index()
        X_ativo_preenchido = X_ativo.ffill()
        y_ativo = y.xs(ativo, level="ativo").sort_index()
        datas = X_ativo.index

        for i in range(lookback - 1, len(datas)):
            janela_datas = datas[i - lookback + 1 : i + 1]
            data_alvo = datas[i]

            janela_X = X_ativo_preenchido.loc[janela_datas]
            alvo = y_ativo.loc[data_alvo]

            if janela_X.isna().to_numpy().any() or pd.isna(alvo):
                continue

            sequencias.append(janela_X.to_numpy())
            alvos.append(float(alvo))
            rotulos.append((ativo, data_alvo))

    if not sequencias:
        indice_vazio = pd.MultiIndex.from_tuples([], names=["ativo", "data"])
        return np.empty((0, lookback, X.shape[1])), np.empty(0), indice_vazio

    indice = pd.MultiIndex.from_tuples(rotulos, names=["ativo", "data"])
    return np.stack(sequencias), np.array(alvos), indice
