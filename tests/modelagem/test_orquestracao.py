"""Testes do protocolo v6 em modelagem/orquestracao.py: alvo z do mês, ensemble
de sementes e o caminho único `prever_walk_forward` (sem vazamento do teste)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from modelagem import orquestracao, particao


def _painel(n_ativos=12, inicio="2015-01-01", n_meses=96, seed=0):
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range(inicio, periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(seed)
    f0 = pd.Series(rng.standard_normal(len(index)), index=index)
    y = pd.Series(0.1 * f0 + 0.02 * rng.standard_normal(len(index)) + 0.05, index=index)
    return pd.DataFrame({"f_0": f0}), y, datas


def test_z_mensal_zera_media_e_padroniza_cada_mes():
    datas = pd.to_datetime(["2020-01-01"] * 3 + ["2020-02-01"] * 2 + ["2020-03-01"])
    z = orquestracao.z_mensal([1.0, 2.0, 3.0, 5.0, 5.0, 7.0], datas)
    np.testing.assert_allclose(z[:3], [-1.0, 0.0, 1.0])  # ddof=1
    np.testing.assert_allclose(z[3:], [0.0, 0.0, 0.0])  # desvio 0 e mês com uma linha -> 0


def test_ensemble_e_a_media_das_previsoes_de_cada_semente():
    X, y, datas = _painel()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")

    def modelo(X_tr, y_tr, X_te, seed=42):
        return pd.Series(float(seed), index=X_te.index)

    prev = orquestracao.rodar_walk_forward(modelo, X, y, janelas, sementes=[0, 1, 2, 5])
    assert np.allclose(prev, 2.0)


def test_padronizar_alvo_treina_no_z_do_mes():
    X, y, datas = _painel()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    vistos = []

    def modelo(X_tr, y_tr, X_te):
        vistos.append(y_tr)
        return pd.Series(0.0, index=X_te.index)

    orquestracao.rodar_walk_forward(modelo, X, y, janelas, padronizar_alvo=True)
    medias = vistos[0].groupby(level="data").mean()
    assert np.allclose(medias, 0.0) and np.allclose(vistos[0].groupby(level="data").std(), 1.0)


PROTOCOLO_TESTE = {
    "alvo_treino": "z_mes", "sementes_selecao": [0], "sementes_previsao": [0, 1],
    "early_stopping": {"epocas_max": 6, "paciencia": 2, "meses_validacao": 24},
}


def test_prever_walk_forward_v6_nao_usa_o_alvo_do_ano_de_teste():
    """Early stopping + alvo z + ensemble: mudar o alvo do ano de teste não pode
    mudar nenhuma previsão (a validação interna fica dentro do treino)."""
    X, y, datas = _painel()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    params = {"hidden_size": 4, "taxa_aprendizado": 3e-3, "tamanho_lote": 64}

    antes = orquestracao.prever_walk_forward("gru", params, X, y, janelas, PROTOCOLO_TESTE)
    y_mexido = y.copy()
    y_mexido[y.index.get_level_values("data") >= "2021-01-01"] = 99.0
    depois = orquestracao.prever_walk_forward("gru", params, X, y_mexido, janelas, PROTOCOLO_TESTE)

    pd.testing.assert_series_equal(antes, depois)


def test_prever_walk_forward_sem_protocolo_e_o_caminho_da_v5():
    X, y, datas = _painel()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    params = {"n_estimators": 20, "max_depth": 3}
    from functools import partial

    from modelagem import arvores

    esperado = orquestracao.rodar_walk_forward(partial(arvores.prever_random_forest, **params), X, y, janelas)
    pd.testing.assert_series_equal(orquestracao.prever_walk_forward("random_forest", params, X, y, janelas), esperado)


def test_sem_protocolo_pedir_sementes_e_erro():
    """Sem protocolo (v5) não há ensemble: ignorar `sementes` em silêncio escondia um bug."""
    import pytest

    X, y, datas = _painel()
    janelas = particao.gerar_janelas_walk_forward(datas, "2021-01-01", "2021-12-31")
    with pytest.raises(ValueError):
        orquestracao.prever_walk_forward("random_forest", {}, X, y, janelas, sementes=[0, 1])
