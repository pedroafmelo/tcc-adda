"""Testes de modelagem/tuning.py -- grades pequenas e sintéticas, sem
depender do painel real. restringir_membros_ibov=False nos testes (a
restrição em si já é testada em test_dados.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from modelagem import tuning


def _painel_com_sinal(n_ativos=15, inicio="2013-01-01", n_meses=108, seed=0):
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range(inicio, periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(seed)

    f0 = pd.Series(rng.standard_normal(len(index)), index=index)
    X = pd.DataFrame({"f_0": f0})
    y = pd.Series(f0 + 0.05 * rng.standard_normal(len(index)), index=index)
    return X, y


def test_tunar_xgboost_devolve_parametros_da_grade_e_score_finito():
    X, y = _painel_com_sinal()
    grade = {"max_depth": [2, 4], "learning_rate": [0.1], "n_estimators": [100]}

    melhores_params, score = tuning.tunar_xgboost(
        X, y, panel=None, restringir_membros_ibov=False, grade=grade
    )

    assert melhores_params["max_depth"] in grade["max_depth"]
    assert melhores_params["learning_rate"] in grade["learning_rate"]
    assert melhores_params["n_estimators"] in grade["n_estimators"]
    assert score > float("-inf")


def test_tunar_random_forest_devolve_parametros_da_grade_e_score_finito():
    X, y = _painel_com_sinal()
    grade = {"n_estimators": [50, 100], "max_depth": [2, 4], "min_samples_leaf": [10]}

    melhores_params, score = tuning.tunar_random_forest(
        X, y, panel=None, restringir_membros_ibov=False, grade=grade
    )

    assert melhores_params["n_estimators"] in grade["n_estimators"]
    assert melhores_params["max_depth"] in grade["max_depth"]
    assert melhores_params["min_samples_leaf"] in grade["min_samples_leaf"]
    assert score > float("-inf")


def test_tunar_lstm_devolve_parametros_da_grade_e_score_finito():
    X, y = _painel_com_sinal()
    grade = {"hidden_size": [8], "taxa_aprendizado": [1e-3], "epocas": [10, 20]}

    melhores_params, score = tuning.tunar_recorrente(
        X, y, panel=None, tipo="lstm", lookback=12, restringir_membros_ibov=False, grade=grade
    )

    assert melhores_params["epocas"] in grade["epocas"]
    assert score > float("-inf")


def test_tunar_xgboost_so_usa_janela_de_tuning_nao_a_de_avaliacao():
    # a janela de tuning (2020-2021) nao pode incluir nenhum mes >= 2022
    X, y = _painel_com_sinal()
    datas = X.index.get_level_values("data")

    from modelagem import particao
    janelas = particao.gerar_janelas_walk_forward(datas, *tuning.JANELA_TUNING, treino_minimo_anos=2)

    for janela in janelas:
        assert janela.teste_fim < pd.Timestamp("2022-01-01")


def test_tunar_recorrente_gru_usa_prever_gru_com_a_grade(monkeypatch):
    """A GRU nunca tinha sido tunada; agora passa pela mesma grade do LSTM."""
    from modelagem import recorrentes

    X, y = _painel_com_sinal()
    chamadas = []

    def gru_falsa(seq_treino, y_treino, seq_teste, seed=42, **hiperparametros):
        chamadas.append(hiperparametros)
        return np.zeros(len(seq_teste))

    monkeypatch.setattr(recorrentes, "prever_gru", gru_falsa)
    grade = {"hidden_size": [8, 16], "taxa_aprendizado": [1e-3], "epocas": [10]}

    tuning.tunar_recorrente(X, y, panel=None, tipo="gru", restringir_membros_ibov=False, grade=grade)

    assert {c["hidden_size"] for c in chamadas} == {8, 16}


def test_grade_sem_nenhuma_nota_devolve_o_primeiro_ponto(monkeypatch):
    """Regressão: com a grade toda -inf os params vinham None e a seleção quebrava no meio."""
    X, y = _painel_com_sinal()
    monkeypatch.setattr(tuning, "_score", lambda *a, **k: float("-inf"))
    grade = {"max_depth": [2, 4], "learning_rate": [0.1], "n_estimators": [20]}

    params, score = tuning.tunar_xgboost(X, y, panel=None, restringir_membros_ibov=False, grade=grade)

    assert params == {"max_depth": 2, "learning_rate": 0.1, "n_estimators": 20} and score == float("-inf")
