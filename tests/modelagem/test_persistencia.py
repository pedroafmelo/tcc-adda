"""modelagem/persistencia.py: treinar_blocos + prever_blocos tem de dar EXATAMENTE
as previsões do caminho oficial (`orquestracao.prever_walk_forward`, protocolo v6)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from modelagem import orquestracao, particao, persistencia

PROTOCOLO = {
    "alvo_treino": "z_mes", "sementes_selecao": [0], "sementes_previsao": [0, 1],
    "early_stopping": {"epocas_max": 6, "paciencia": 2, "meses_validacao": 24},
}
PARAMS = {
    "random_forest": {"n_estimators": 20, "max_depth": 3, "min_samples_leaf": 5},
    "xgboost": {"max_depth": 2, "learning_rate": 0.1, "n_estimators": 20},
    "gru": {"hidden_size": 4, "taxa_aprendizado": 0.003, "tamanho_lote": 64},
}


def _dados(n_ativos=10, n_meses=84, seed=0):
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range("2015-01-01", periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(seed)
    X = pd.DataFrame({"f_0": rng.standard_normal(len(index)), "f_1": rng.standard_normal(len(index))}, index=index)
    y = pd.Series(0.1 * X["f_0"] + 0.02 * rng.standard_normal(len(index)), index=index)
    y[y.sample(frac=0.05, random_state=1).index] = np.nan  # não-membros / sem retorno
    return X, y, datas


@pytest.mark.parametrize("modelo", ["random_forest", "xgboost", "gru"])
def test_igual_ao_walk_forward_oficial(modelo):
    X, y, datas = _dados()
    janelas = particao.gerar_janelas_walk_forward(datas, "2020-01-01", "2021-12-31")

    oficial = orquestracao.prever_walk_forward(modelo, PARAMS[modelo], X, y, janelas, PROTOCOLO)
    modelos = persistencia.treinar_blocos(modelo, PARAMS[modelo], X, y, janelas, PROTOCOLO)
    persistidas = persistencia.prever_blocos(modelo, modelos, X, y, janelas)

    assert sorted(modelos) == [2020, 2021] and all(len(v) == 2 for v in modelos.values())
    # RF com n_jobs=-1 soma as árvores em threads: a ordem da soma varia e muda o
    # último bit (~1e-16) até entre duas rodadas do próprio caminho oficial
    exato = modelo != "random_forest"
    pd.testing.assert_series_equal(persistidas, oficial, check_exact=exato, rtol=1e-12, atol=1e-14, check_names=False)


@pytest.mark.parametrize("modelo", ["xgboost", "gru"])
def test_salvar_e_carregar_preve_igual(tmp_path, modelo):
    X, y, datas = _dados()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    modelos = persistencia.treinar_blocos(modelo, PARAMS[modelo], X, y, janelas, PROTOCOLO)

    persistencia.salvar(modelos, tmp_path / "m")
    carregados = persistencia.carregar(tmp_path / "m")

    pd.testing.assert_series_equal(persistencia.prever_blocos(modelo, carregados, X, y, janelas),
                                   persistencia.prever_blocos(modelo, modelos, X, y, janelas), check_exact=True)


@pytest.mark.parametrize("modelo", ["random_forest", "gru"])
def test_mes_futuro_sem_alvo_recebe_previsao(modelo):
    X, y, datas = _dados()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    ultimo = datas[-1]
    y_futuro = y.copy()
    y_futuro[y_futuro.index.get_level_values("data") == ultimo] = np.nan  # mês ainda sem retorno

    modelos = persistencia.treinar_blocos(modelo, PARAMS[modelo], X, y_futuro, janelas, PROTOCOLO)
    sem_regra = persistencia.prever_blocos(modelo, modelos, X, y_futuro, janelas)
    previsoes = persistencia.prever_blocos(modelo, modelos, X, y_futuro, janelas, fim_avaliacao=datas[-2])

    assert (sem_regra.index.get_level_values("data") == ultimo).sum() == 0  # caminho oficial: sem alvo, sem previsão
    no_ultimo = previsoes[previsoes.index.get_level_values("data") == ultimo]
    assert len(no_ultimo) == 10  # depois do fim da avaliação basta ter as features


def test_mes_com_alvo_mantem_a_regra_oficial():
    X, y, datas = _dados()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    modelos = persistencia.treinar_blocos("random_forest", PARAMS["random_forest"], X, y, janelas, PROTOCOLO)
    previsoes = persistencia.prever_blocos("random_forest", modelos, X, y, janelas)
    sem_alvo = y[y.isna() & (y.index.get_level_values("data") >= "2021-01-01")].index
    assert previsoes.index.intersection(sem_alvo).empty


def test_ano_sem_modelo_da_erro_claro():
    X, y, datas = _dados()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    with pytest.raises(KeyError, match="2021"):
        persistencia.prever_blocos("xgboost", {}, X, y, janelas)
