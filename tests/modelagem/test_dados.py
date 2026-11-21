"""Testes de modelagem/dados.py -- painel sintético pequeno, sem depender do
painel real (mesma convenção de tests/mega_brain/test_runner.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from modelagem import dados


def _painel_valido(n_ativos=4, n_meses=6) -> pd.DataFrame:
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range("2020-01-01", periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    return pd.DataFrame({"preco": rng.uniform(10, 100, len(index)), "peso_ibov": 1.0}, index=index)


def test_validar_painel_aceita_painel_bem_formado():
    dados.validar_painel(_painel_valido())  # não deve levantar


def test_validar_painel_rejeita_nomes_de_indice_errados():
    panel = _painel_valido()
    panel.index = panel.index.set_names(["ticker", "mes"])
    with pytest.raises(ValueError, match="ativo, data"):
        dados.validar_painel(panel)


def test_validar_painel_rejeita_duplicata():
    panel = _painel_valido()
    duplicada = pd.concat([panel, panel.iloc[[0]]])
    with pytest.raises(ValueError, match="duplicadas"):
        dados.validar_painel(duplicada)


def test_validar_painel_rejeita_fora_de_ordem():
    panel = _painel_valido().sort_index(ascending=False)
    with pytest.raises(ValueError, match="ordenado"):
        dados.validar_painel(panel)


def test_validar_painel_rejeita_grade_incompleta():
    panel = _painel_valido()
    incompleta = panel.drop(panel.index[0])
    with pytest.raises(ValueError, match="grade completa"):
        dados.validar_painel(incompleta)


def test_montar_matriz_features_uma_coluna_por_candidata():
    panel = _painel_valido()
    config = [
        {"id": 0, "code": "def compute_feature(panel):\n    return panel['preco']\n"},
        {"id": 1, "code": "def compute_feature(panel):\n    return -panel['preco']\n"},
    ]

    X = dados.montar_matriz_features(config, panel)

    assert list(X.columns) == ["f_0", "f_1"]
    assert X.index.equals(panel.index)
    # f_1 é o oposto de f_0 -- depois de normalizar (z-score por data), o
    # oposto de uma série vira o negativo do z-score, não fica igual
    assert (X["f_1"].dropna() == -X["f_0"].dropna()).all()


def test_montar_matriz_features_preenche_nan_isolado_com_ffill():
    # regressao da Etapa 5: normalizar_cross_sectional pode devolver NaN pro
    # mes inteiro quando o desvio padrao cross-sectional daquele mes e zero
    # -- mesmo achado do gap do LSTM (sequencias.py), agora no caminho
    # tabular. Um NaN isolado (com valor anterior disponivel) deve ser
    # preenchido via ffill, nao sobreviver como NaN.
    panel = _painel_valido(n_ativos=3, n_meses=4)
    datas = panel.index.get_level_values("data").unique()

    # "preco" identico pros 3 ativos no terceiro mes -- desvio padrao
    # cross-sectional zero, normalizar_cross_sectional devolve NaN pra todo
    # mundo nesse mes
    panel = panel.copy()
    panel.loc[(slice(None), datas[2]), "preco"] = 50.0

    config = [{"id": 0, "code": "def compute_feature(panel):\n    return panel['preco']\n"}]

    X = dados.montar_matriz_features(config, panel)

    assert X["f_0"].notna().all()
    for ativo in panel.index.get_level_values("ativo").unique():
        serie = X["f_0"].xs(ativo, level="ativo")
        assert serie.loc[datas[2]] == pytest.approx(serie.loc[datas[1]])


def test_filtrar_membros_ibov_so_mantem_meses_em_que_era_membro():
    panel = _painel_valido(n_ativos=3, n_meses=4)
    ativos = panel.index.get_level_values("ativo").unique()
    datas = panel.index.get_level_values("data").unique()

    # A0: membro sempre. A1: membro só no primeiro mês. A2: nunca membro.
    peso_ibov = pd.Series(np.nan, index=panel.index)
    peso_ibov.loc[(ativos[0], slice(None))] = 1.0
    peso_ibov.loc[(ativos[1], datas[0])] = 1.0
    panel = panel.assign(peso_ibov=peso_ibov)

    previsoes = pd.Series(1.0, index=panel.index)

    filtrado = dados.filtrar_membros_ibov(previsoes, panel)

    ativos_no_resultado = set(filtrado.index.get_level_values("ativo"))
    assert ativos_no_resultado == {ativos[0], ativos[1]}
    assert len(filtrado.xs(ativos[1], level="ativo")) == 1  # só o primeiro mês
    assert len(filtrado.xs(ativos[0], level="ativo")) == len(datas)  # todos os meses


def test_filtrar_membros_ibov_respeita_o_indice_da_serie_recebida():
    panel = _painel_valido(n_ativos=2, n_meses=3)
    panel = panel.assign(peso_ibov=1.0)  # todo mundo é membro

    # previsoes só cobre um subconjunto do índice do painel (ex.: walk-forward parcial)
    previsoes = pd.Series(1.0, index=panel.index[:2])

    filtrado = dados.filtrar_membros_ibov(previsoes, panel)

    assert len(filtrado) == 2
