"""SJM persistido: ajustar -> salvar -> carregar -> decodificar online tem de dar o
mesmo que o caminho oficial, e decodificar uma série mais longa não muda o passado."""

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd

from regime import sjm


def _serie(n=180, seed=0):
    rng = np.random.default_rng(seed)
    datas = pd.date_range("2010-01-01", periods=n, freq="MS")
    estado = (np.sin(np.arange(n) / 9) > 0.6).astype(float)  # trechos de "estresse"
    dados = {
        "vix": 15 + 15 * estado + rng.normal(0, 2, n),
        "ipca": 0.4 + 0.3 * estado + rng.normal(0, 0.1, n),
        "retorno_ibovespa": 0.01 - 0.04 * estado + rng.normal(0, 0.03, n),
        "vol_mercado": 0.01 + 0.01 * estado + rng.normal(0, 0.002, n),
    }
    return pd.DataFrame(dados, index=datas)


def _ajustar(serie):
    treino_proc, completo_proc, clipper, scaler = sjm.preparar_dados_com_transformadores(serie)
    modelo = sjm.ajustar_modelo_final(treino_proc, serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"],
                                      n_components=2, jump_penalty=5.0, max_feats=4.0)
    return modelo, completo_proc, {"modelo": modelo, "clipper": clipper, "scaler": scaler, "colunas": list(serie.columns)}


def test_preparar_dados_igual_ao_antigo():
    serie = _serie()
    treino, completo = sjm.preparar_dados(serie)
    treino2, completo2, _, _ = sjm.preparar_dados_com_transformadores(serie)
    pd.testing.assert_frame_equal(treino, treino2)
    pd.testing.assert_frame_equal(completo, completo2)


def test_salvo_decodifica_igual_ao_oficial(tmp_path):
    serie = _serie()
    modelo, completo_proc, artefato = _ajustar(serie)
    joblib.dump(artefato, tmp_path / "sjm.joblib")

    carregado = joblib.load(tmp_path / "sjm.joblib")

    pd.testing.assert_series_equal(sjm.regime_online(carregado, serie), modelo.predict_online(completo_proc))


def test_serie_mais_longa_nao_muda_o_passado():
    serie = _serie(n=200)
    _, _, artefato = _ajustar(serie.iloc[:180])
    curta = sjm.regime_online(artefato, serie.iloc[:180])
    longa = sjm.regime_online(artefato, serie)
    pd.testing.assert_series_equal(longa.iloc[:180], curta)
