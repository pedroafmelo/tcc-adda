"""Testes de regime/sjm.py -- séries sintéticas com um bloco de "estresse"
bem separado (média mais alta) dentro do treino e outro dentro da avaliação,
sem depender do painel real (mesma convenção de tests/modelagem)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from regime import sjm

BLOCO_ESTRESSE_TREINO = ("2015-06-01", "2016-03-01")
BLOCO_ESTRESSE_AVALIACAO = ("2022-03-01", "2022-09-01")


def _serie_sintetica(inicio="2010-01-01", n_meses=198, seed=0) -> pd.DataFrame:
    datas = pd.date_range(inicio, periods=n_meses, freq="MS")
    rng = np.random.RandomState(seed)

    regime_real = pd.Series(0, index=datas)
    regime_real.loc[BLOCO_ESTRESSE_TREINO[0]:BLOCO_ESTRESSE_TREINO[1]] = 1
    regime_real.loc[BLOCO_ESTRESSE_AVALIACAO[0]:BLOCO_ESTRESSE_AVALIACAO[1]] = 1

    colunas = {}
    for nome in ["f0", "f1", "f2"]:
        base = np.where(regime_real.values == 1, 4.0, 0.0)
        colunas[nome] = base + rng.standard_normal(n_meses) * 0.3
    return pd.DataFrame(colunas, index=datas)


def test_padronizacao_do_treino_nao_muda_se_alterar_dados_futuros():
    """Regressão de look-ahead no pré-processamento: scaler/clipper são
    ajustados só até FIM_TREINO -- alterar dados depois disso não pode
    mudar os valores padronizados do próprio treino."""
    serie = _serie_sintetica()
    _, completo_proc = sjm.preparar_dados(serie)

    serie_alterada = serie.copy()
    serie_alterada.loc["2023-01-01":, :] += 1000.0
    _, completo_proc_alterado = sjm.preparar_dados(serie_alterada)

    pd.testing.assert_frame_equal(
        completo_proc.loc[: sjm.FIM_TREINO],
        completo_proc_alterado.loc[: sjm.FIM_TREINO],
    )


def test_decodificar_avaliacao_recorta_exatamente_a_janela_de_avaliacao():
    serie = _serie_sintetica()
    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = pd.Series(0.0, index=treino_proc.index)

    modelo = sjm.ajustar_modelo_final(
        treino_proc, retorno_treino, n_components=2, jump_penalty=1.0, max_feats=2
    )
    resultado = sjm.decodificar_avaliacao(modelo, completo_proc)

    assert resultado.index.min() == pd.Timestamp(sjm.INICIO_AVALIACAO)
    assert resultado.index.max() == pd.Timestamp(sjm.FIM_AVALIACAO)


def test_predict_online_nao_usa_dados_futuros():
    """O ponto central da Etapa 4: `.predict_online()` não pode mudar o
    rótulo de um mês por causa de dados de meses posteriores -- diferente
    de `.predict()` (Viterbi, decodifica a sequência inteira de uma vez)."""
    serie = _serie_sintetica()
    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = pd.Series(0.0, index=treino_proc.index)

    modelo = sjm.ajustar_modelo_final(
        treino_proc, retorno_treino, n_components=2, jump_penalty=1.0, max_feats=2
    )
    labels_original = sjm.decodificar_avaliacao(modelo, completo_proc)

    serie_alterada = serie.copy()
    serie_alterada.loc["2023-06-01":, :] += 500.0
    _, completo_proc_alterado = sjm.preparar_dados(serie_alterada)
    labels_alterado = sjm.decodificar_avaliacao(modelo, completo_proc_alterado)

    antes = labels_original.loc[:"2023-05-01"]
    antes_alterado = labels_alterado.loc[:"2023-05-01"]
    pd.testing.assert_series_equal(antes, antes_alterado)


def test_modelo_recupera_o_bloco_de_estresse_sintetico_na_avaliacao():
    """Checagem de sanidade: com um sinal sintético bem separado, o SJM
    precisa isolar o bloco de estresse injetado em 2022 como um único
    estado, diferente do resto do período de avaliação."""
    serie = _serie_sintetica()
    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = pd.Series(0.0, index=treino_proc.index)

    modelo = sjm.ajustar_modelo_final(
        treino_proc, retorno_treino, n_components=2, jump_penalty=1.0, max_feats=2
    )
    labels = sjm.decodificar_avaliacao(modelo, completo_proc)

    dentro = labels.loc[BLOCO_ESTRESSE_AVALIACAO[0]:BLOCO_ESTRESSE_AVALIACAO[1]]
    antes = labels.loc["2022-01-01":"2022-02-01"]
    depois = labels.loc["2022-10-01":"2022-12-01"]

    assert dentro.nunique() == 1
    assert dentro.iloc[0] != antes.iloc[0]
    assert dentro.iloc[0] != depois.iloc[0]


def test_janela_sjm_igual_a_do_painel():
    """Fonte única da janela de avaliação: o SJM não pode ter cópia própria
    que fique dessincronizada de `painel.JANELA_AVALIACAO`."""
    from mega_brain import painel

    assert sjm.INICIO_AVALIACAO == painel.JANELA_AVALIACAO[0]
    fim_painel = pd.Timestamp(painel.JANELA_AVALIACAO[1]).to_period("M").to_timestamp()
    assert pd.Timestamp(sjm.FIM_AVALIACAO) == fim_painel
