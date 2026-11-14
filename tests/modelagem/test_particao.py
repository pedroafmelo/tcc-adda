"""Testes de modelagem/particao.py -- painel sintético cobrindo várias janelas
de walk-forward."""

from __future__ import annotations

import pandas as pd
import pytest

from modelagem import particao


def _painel_sintetico(inicio="2018-01-01", n_meses=96):
    ativos = ["A", "B", "C"]
    datas = pd.date_range(inicio, periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    X = pd.DataFrame({"f_0": range(len(index))}, index=index, dtype=float)
    y = pd.Series(range(len(index)), index=index, dtype=float)
    return X, y, datas


def test_gerar_janelas_walk_forward_um_bloco_por_ano():
    _, _, datas = _painel_sintetico()  # 2018-01 a 2025-12

    janelas = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2024-12-31")

    assert [j.ano for j in janelas] == [2022, 2023, 2024]
    assert janelas[0].teste_inicio == pd.Timestamp("2022-01-01")
    assert janelas[0].teste_fim == pd.Timestamp("2022-12-31")


def test_gerar_janelas_walk_forward_rejeita_treino_insuficiente():
    _, _, datas = _painel_sintetico(inicio="2021-06-01", n_meses=24)  # só ~7 meses antes de 2022

    with pytest.raises(ValueError, match="mínimo"):
        particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2024-12-31", treino_minimo_anos=2)


def test_dividir_treino_teste_treino_nunca_ve_o_ano_de_teste():
    X, y, datas = _painel_sintetico()
    janela = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2024-12-31")[0]

    X_treino, y_treino, X_teste, y_teste = particao.dividir_treino_teste(X, y, janela)

    datas_treino = X_treino.index.get_level_values("data")
    datas_teste = X_teste.index.get_level_values("data")
    assert datas_treino.max() < pd.Timestamp("2022-01-01")
    assert datas_teste.min() == pd.Timestamp("2022-01-01")
    assert datas_teste.max() == pd.Timestamp("2022-12-01")
    assert len(y_treino) == len(X_treino)
    assert len(y_teste) == len(X_teste)


def test_dividir_treino_teste_janelas_expandem_sem_sobrepor():
    X, y, datas = _painel_sintetico()
    janelas = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2024-12-31")

    tamanhos_treino = []
    for janela in janelas:
        X_treino, _, _, _ = particao.dividir_treino_teste(X, y, janela)
        tamanhos_treino.append(len(X_treino))

    # expanding window: cada ano de treino é estritamente maior que o anterior
    assert tamanhos_treino[0] < tamanhos_treino[1] < tamanhos_treino[2]
