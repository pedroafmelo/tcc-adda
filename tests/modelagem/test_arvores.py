"""Testes de modelagem/arvores.py + modelagem/orquestracao.py juntos: sinal
sintético forte (y quase igual a uma das features) precisa produzir IC alto
depois do walk-forward completo -- prova que a cadeia toda (split, treino,
previsão, pontuação) funciona de ponta a ponta, não só a plumbing."""

from __future__ import annotations

import numpy as np
import pandas as pd

from modelagem import arvores, avaliacao, orquestracao, particao


def _painel_com_sinal(n_ativos=20, inicio="2015-01-01", n_meses=108, seed=0):
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range(inicio, periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(seed)

    f0 = pd.Series(rng.standard_normal(len(index)), index=index)
    f1 = pd.Series(rng.standard_normal(len(index)), index=index)  # ruído puro
    X = pd.DataFrame({"f_0": f0, "f_1": f1})
    y = f0 + 0.05 * rng.standard_normal(len(index))  # sinal forte + ruído pequeno
    return X, pd.Series(y, index=index), datas


def test_random_forest_recupera_sinal_forte_via_walk_forward():
    X, y, datas = _painel_com_sinal()
    janelas = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2023-12-31")

    previsoes = orquestracao.rodar_walk_forward(arvores.prever_random_forest, X, y, janelas)
    resultado = avaliacao.avaliar_previsoes(previsoes, y)

    assert resultado.ic_medio > 0.5


def test_xgboost_recupera_sinal_forte_via_walk_forward():
    X, y, datas = _painel_com_sinal()
    janelas = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2023-12-31")

    previsoes = orquestracao.rodar_walk_forward(arvores.prever_xgboost, X, y, janelas)
    resultado = avaliacao.avaliar_previsoes(previsoes, y)

    assert resultado.ic_medio > 0.5


def test_treinar_random_forest_aceita_hiperparametros_via_kwargs():
    X, y, _ = _painel_com_sinal()

    modelo = arvores.treinar_random_forest(X, y, n_estimators=50, max_depth=2, min_samples_leaf=5)

    assert modelo.n_estimators == 50
    assert modelo.max_depth == 2
    assert modelo.min_samples_leaf == 5


def test_prever_random_forest_repassa_hiperparametros():
    X, y, datas = _painel_com_sinal()
    treino = X.index.get_level_values("data") < "2023-01-01"
    teste = ~treino

    previsoes = arvores.prever_random_forest(
        X[treino], y[treino], X[teste], n_estimators=50, max_depth=2
    )

    assert len(previsoes) == teste.sum()


def test_importancia_features_da_mais_peso_pra_feature_com_sinal():
    X, y, _ = _painel_com_sinal()
    modelo = arvores.treinar_random_forest(X, y)

    importancias = arvores.importancia_features(modelo)

    assert importancias.index[0] == "f_0"


def test_rodar_walk_forward_previsoes_cobrem_toda_janela_de_avaliacao():
    X, y, datas = _painel_com_sinal()
    janelas = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2023-12-31")

    previsoes = orquestracao.rodar_walk_forward(arvores.prever_random_forest, X, y, janelas)

    datas_previstas = previsoes.index.get_level_values("data").unique()
    assert datas_previstas.min() == pd.Timestamp("2022-01-01")
    assert datas_previstas.max() == pd.Timestamp("2023-12-01")
