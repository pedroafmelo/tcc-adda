"""Testes de alocacao/covariancia.py."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alocacao import covariancia


def test_retorno_realizado_e_o_retorno_ja_realizado_nao_o_futuro():
    ativos = ["A0", "A1"]
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame(index=index)
    panel["preco"] = [100, 110, 121, 50, 45, 40.5]
    panel["volume_financeiro"] = 1_000_000  # bem acima de VOLUME_MINIMO

    retorno = covariancia.retorno_realizado(panel)

    # A0: 100 -> 110 -> 121, alta de 10% em cada mes (realizada, sem shift pra frente)
    assert retorno.loc[("A0", "2020-02-01")] == pytest.approx(0.10)
    assert retorno.loc[("A0", "2020-03-01")] == pytest.approx(0.10)
    # A1: 50 -> 45 -> 40.5, queda de 10% em cada mes
    assert retorno.loc[("A1", "2020-02-01")] == pytest.approx(-0.10)
    assert retorno.loc[("A1", "2020-03-01")] == pytest.approx(-0.10)


def test_retorno_realizado_primeiro_mes_de_cada_ativo_e_nulo():
    # sem preco anterior, nao da pra calcular -- nao pode vir preenchido
    # (isso seria look-ahead ou um forward-fill escondido)
    ativos = ["A0", "A1"]
    datas = pd.date_range("2020-01-01", periods=2, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame(index=index)
    panel["preco"] = [100, 110, 50, 55]
    panel["volume_financeiro"] = 1_000_000  # bem acima de VOLUME_MINIMO

    retorno = covariancia.retorno_realizado(panel)

    assert pd.isna(retorno.loc[("A0", "2020-01-01")])
    assert pd.isna(retorno.loc[("A1", "2020-01-01")])


def test_retorno_realizado_descarta_retorno_com_base_em_mes_sem_liquidez():
    # regressao do caso real do ASAI3: preco de referencia de listagem sem
    # volume nenhum por tras (fev/2021, volume=0) produzia um retorno
    # "fantasma" de +402% no mes seguinte -- esse retorno precisa sair NaN
    ativos = ["A0"]
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame(index=index)
    panel["preco"] = [2.79, 14.02, 15.0]  # 2020-02 -> 2020-03: +402% (o "ASAI3")
    panel["volume_financeiro"] = [1_000_000, 0.0, 4_000_000]  # 2020-02 sem negociacao

    retorno = covariancia.retorno_realizado(panel)

    # retorno de 2020-02 (base = preco de 2020-01, volume normal) fica valido
    assert not pd.isna(retorno.loc[("A0", "2020-02-01")])
    # retorno de 2020-03 (base = preco de 2020-02, volume ZERO) precisa sair NaN
    assert pd.isna(retorno.loc[("A0", "2020-03-01")])


def _panel_para_covariancia():
    """30 meses (2020-01 a 2022-06) -- o suficiente pra A0/A1 passarem do
    minimo de 24 meses de historico exigido por `membros_investiveis` antes
    de `data_corte` (2022-04-01, deixando ainda 2 meses depois pra testar
    look-ahead). A2 nunca eh membro do Ibov (peso_ibov sempre nulo)."""
    ativos = ["A0", "A1", "A2"]
    n_meses = 30
    datas = pd.date_range("2020-01-01", periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)

    precos = {}
    for ativo in ("A0", "A1"):
        retornos_mensais = rng.normal(0.0, 0.05, n_meses - 1)
        precos[ativo] = 100 * np.concatenate([[1.0], np.cumprod(1 + retornos_mensais)])
    precos["A2"] = np.full(n_meses, 10.0)

    panel = pd.DataFrame(index=index)
    panel["preco"] = np.concatenate([precos[a] for a in ativos])
    panel["peso_ibov"] = (
        [1.0] * n_meses + [1.0] * n_meses + [float("nan")] * n_meses
    )
    panel["volume_financeiro"] = 1_000_000  # bem acima de VOLUME_MINIMO
    return panel


def test_matriz_covariancia_restringe_aos_membros_e_bate_com_conta_direta():
    panel = _panel_para_covariancia()
    retorno = covariancia.retorno_realizado(panel)
    data_corte = pd.Timestamp("2022-04-01")

    sigma = covariancia.matriz_covariancia(retorno, panel, data_corte)

    # A2 nunca foi membro do Ibov -- nao pode aparecer na matriz
    assert set(sigma.columns) == {"A0", "A1"}

    # conta direta: pivota o mesmo retorno historico (< data_corte) e
    # restringe aos mesmos 2 ativos -- exatamente o que a funcao deveria
    # fazer por dentro (delega a aritmetica em si pro .cov() do pandas)
    retorno_historico = retorno[retorno.index.get_level_values("data") < data_corte]
    esperado = retorno_historico.unstack(level="ativo")[["A0", "A1"]].cov()
    pd.testing.assert_frame_equal(sigma, esperado, check_names=False)


def test_matriz_covariancia_nao_usa_retorno_de_data_corte_em_diante():
    panel = _panel_para_covariancia()
    retorno = covariancia.retorno_realizado(panel)
    data_corte = pd.Timestamp("2022-04-01")

    sigma_original = covariancia.matriz_covariancia(retorno, panel, data_corte)

    # altera drasticamente o preco de A0 EM data_corte -- isso muda o
    # retorno realizado de data_corte, que nao deveria influenciar Sigma
    # calculada PRA data_corte
    panel_alterado = panel.copy()
    panel_alterado.loc[("A0", data_corte), "preco"] = 999999.0
    retorno_alterado = covariancia.retorno_realizado(panel_alterado)
    sigma_alterada = covariancia.matriz_covariancia(retorno_alterado, panel_alterado, data_corte)

    pd.testing.assert_frame_equal(sigma_original, sigma_alterada)


def test_pesos_mercado_normaliza_e_restringe_aos_membros():
    panel = _panel_para_covariancia()
    retorno = covariancia.retorno_realizado(panel)
    data_corte = pd.Timestamp("2022-04-01")

    pesos = covariancia.pesos_mercado(panel, data_corte, retorno)

    # A2 nunca foi membro do Ibov -- nao pode aparecer nos pesos de mercado
    assert set(pesos.index) == {"A0", "A1"}
    assert pesos.sum() == pytest.approx(1.0)
    # A0 e A1 tem peso_ibov igual (1.0 cada) -- normalizado, 50%/50%
    assert pesos["A0"] == pytest.approx(0.5)
    assert pesos["A1"] == pytest.approx(0.5)


def test_membros_investiveis_exclui_quem_tem_pouco_historico():
    # regressao do caso real (IGTI11, 1 mes de historico) -- um ativo que E
    # membro do Ibov mas tem poucochissimo retorno historico nao pode entrar
    # no calculo de Sigma/w_mkt (covariancia amostral fica indefinida)
    panel = _panel_para_covariancia()
    retorno = covariancia.retorno_realizado(panel)
    data_corte = pd.Timestamp("2022-04-01")

    # A2 nao eh membro (peso_ibov nulo) -- some tanto pela falta de peso
    # quanto pela falta de historico real, mas o teste foca no segundo motivo:
    # A1 tem historico de sobra, entao so A2 deveria sumir aqui
    membros = covariancia.membros_investiveis(panel, retorno, data_corte, minimo_meses=24)
    assert set(membros) == {"A0", "A1"}

    # com um minimo maior que o historico disponivel, ninguem sobra
    membros_exigentes = covariancia.membros_investiveis(panel, retorno, data_corte, minimo_meses=100)
    assert len(membros_exigentes) == 0


def test_prior_equilibrio_e_delta_vezes_sigma_vezes_pesos():
    panel = _panel_para_covariancia()
    retorno = covariancia.retorno_realizado(panel)
    data_corte = pd.Timestamp("2022-04-01")

    sigma = covariancia.matriz_covariancia(retorno, panel, data_corte)
    pesos = covariancia.pesos_mercado(panel, data_corte, retorno)
    delta = 2.5

    pi = covariancia.prior_equilibrio(sigma, pesos, delta)

    esperado = sigma.dot(pesos) * delta
    pd.testing.assert_series_equal(pi, esperado)
    assert not pi.isna().any()


def test_pesos_mercado_alinha_com_colunas_da_matriz_covariancia():
    panel = _panel_para_covariancia()
    retorno = covariancia.retorno_realizado(panel)
    data_corte = pd.Timestamp("2022-04-01")

    sigma = covariancia.matriz_covariancia(retorno, panel, data_corte)
    pesos = covariancia.pesos_mercado(panel, data_corte, retorno)

    assert set(sigma.columns) == set(pesos.index)


def _panel_com_cdi(datas, cdi_valor=0.5, ativos=("A0",)):
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame(index=index)
    panel["cdi"] = cdi_valor
    return panel


def test_delta_mercado_usa_piso_quando_estimativa_sai_negativa():
    # ibov cai bastante, cdi positivo -- excedente medio claramente negativo
    datas = pd.date_range("2020-01-01", periods=4, freq="MS")
    retorno_ibov_futuro = pd.Series([-0.10, -0.08, -0.05, 0.0], index=datas)
    panel = _panel_com_cdi(datas)

    delta = covariancia.delta_mercado(retorno_ibov_futuro, panel, pd.Timestamp("2020-04-01"))

    assert delta == 2.5


def test_delta_mercado_nao_usa_retorno_do_mes_de_data_corte():
    # ibov bem acima do cdi -- delta positivo, NAO cai no piso (senao o teste
    # nao provaria nada: os dois lados dariam 2.5 de qualquer jeito)
    datas = pd.date_range("2020-01-01", periods=5, freq="MS")
    retorno_ibov_futuro = pd.Series([0.05, 0.04, 0.06, 0.03, 0.02], index=datas)
    panel = _panel_com_cdi(datas)
    data_corte = pd.Timestamp("2020-04-01")

    delta_original = covariancia.delta_mercado(retorno_ibov_futuro, panel, data_corte)
    assert delta_original != 2.5

    # retorno "futuro" de 2020-03 se torna, via .shift(1), o retorno
    # realizado EM data_corte (2020-04) -- nao pode influenciar o delta
    # calculado pra data_corte (regressao do bug do <= corrigido acima)
    retorno_alterado = retorno_ibov_futuro.copy()
    retorno_alterado.loc["2020-03-01"] = 999.0
    delta_alterado = covariancia.delta_mercado(retorno_alterado, panel, data_corte)

    assert delta_original == pytest.approx(delta_alterado)


def test_retorno_realizado_tem_nome_retorno_realizado():
    ativos = ["A0"]
    datas = pd.date_range("2020-01-01", periods=2, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame(index=index)
    panel["preco"] = [100, 110]
    panel["volume_financeiro"] = 1_000_000  # bem acima de VOLUME_MINIMO

    retorno = covariancia.retorno_realizado(panel)

    assert retorno.name == "retorno_realizado"


def _cov_de(correlacao, desvios):
    desvios = np.asarray(desvios)
    ativos = [f"A{i}" for i in range(len(desvios))]
    cov = np.asarray(correlacao) * np.outer(desvios, desvios)
    return pd.DataFrame(cov, index=ativos, columns=ativos)


def test_projetar_corrige_matriz_impossivel_e_preserva_a_variancia_de_cada_ativo():
    """A~B e B~C muito positivos com A~C muito negativo é impossível (autovalor
    negativo) -- é o tipo de incoerência que a covariância par a par, com
    históricos de tamanhos diferentes, produz no painel real."""
    impossivel = _cov_de([[1, 0.9, -0.9], [0.9, 1, 0.9], [-0.9, 0.9, 1]], [0.1, 0.2, 0.3])
    assert np.linalg.eigvalsh(impossivel.values).min() < 0

    valida = covariancia.projetar_semidefinida(impossivel)

    assert np.linalg.eigvalsh(valida.values).min() >= -1e-12
    assert np.diag(valida.values) == pytest.approx(np.diag(impossivel.values))
    assert np.allclose(valida.values, valida.values.T)


def test_projetar_nao_mexe_em_matriz_ja_valida():
    valida = _cov_de([[1, 0.3, 0.1], [0.3, 1, 0.2], [0.1, 0.2, 1]], [0.1, 0.2, 0.3])
    pd.testing.assert_frame_equal(covariancia.projetar_semidefinida(valida), valida)


def test_black_litterman_sem_views_reproduz_a_carteira_de_mercado():
    """Com covariância válida e nenhuma view, o posterior é o prior de
    equilíbrio e o Markowitz devolve a própria carteira de mercado -- o teste
    que teria pego a covariância inválida (BL sem informação apostando 10% em
    ações pequenas)."""
    from alocacao import black_litterman, markowitz, views

    sigma = _cov_de(
        [[1, .3, .2, .1, .2], [.3, 1, .25, .15, .1], [.2, .25, 1, .3, .2], [.1, .15, .3, 1, .25], [.2, .1, .2, .25, 1]],
        [0.08, 0.10, 0.12, 0.09, 0.11],
    )
    w_mkt = pd.Series([0.30, 0.25, 0.20, 0.15, 0.10], index=sigma.index)
    pi = covariancia.prior_equilibrio(sigma, w_mkt, 2.5)
    sem_views = pd.Series(dtype=float)

    posterior, m = black_litterman.posterior_black_litterman(sigma, pi, sem_views, views.omega_das_views(sigma, sem_views), tau=views.TAU)
    # o otimizador usa Sigma, não Sigma+M (Idzorek, 2005): com Sigma+M o ótimo
    # sem views é w_mkt/(1+tau) e a restrição de somar 1 "completa" os 4,8%
    # com a carteira de mínima variância, distorcendo os pesos
    pesos = markowitz.otimizar_pesos(posterior, sigma, 2.5, peso_maximo=1.0)

    assert pesos.values == pytest.approx(w_mkt.values, abs=1e-4)


def test_encolher_correlacoes_preserva_variancias_e_puxa_para_zero():
    cov = _cov_de([[1, 0.8, 0.6], [0.8, 1, 0.7], [0.6, 0.7, 1]], [0.1, 0.2, 0.3])

    encolhida = covariancia.encolher_correlacoes(cov, intensidade=0.25)

    assert np.diag(encolhida.values) == pytest.approx(np.diag(cov.values))
    corr = encolhida.values / np.outer([0.1, 0.2, 0.3], [0.1, 0.2, 0.3])
    assert corr[0, 1] == pytest.approx(0.75 * 0.8)
    assert np.linalg.eigvalsh(encolhida.values).min() > 0


def test_intensidade_ledoit_wolf_fica_entre_zero_e_um():
    rng = np.random.RandomState(0)
    janela = pd.DataFrame(rng.standard_normal((60, 20)))
    assert 0 <= covariancia.intensidade_ledoit_wolf(janela) <= 1


def test_intensidade_sem_dados_suficientes_e_zero():
    """Janela comum sem ativos com histórico completo: não há como estimar,
    então não encolhe (em vez de quebrar)."""
    assert covariancia.intensidade_ledoit_wolf(pd.DataFrame(index=range(27))) == 0.0


def test_volatilidade_residual_tira_o_mercado_e_so_usa_o_passado():
    """ω = desvio do resíduo contra o Ibovespa: um ativo que é 1,5 × Ibov + ruído
    tem ω ≈ desvio do ruído; meses >= data_corte não entram."""
    rng = np.random.default_rng(0)
    datas = pd.date_range("2010-01-01", periods=120, freq="MS")
    ibov_realizado = pd.Series(rng.normal(0.01, 0.05, len(datas)), index=datas)
    ruido = rng.normal(0, 0.02, len(datas))
    retorno = pd.concat({"A": 1.5 * ibov_realizado + ruido, "B": pd.Series(ruido, index=datas)}, names=["ativo", "data"])
    ibov_futuro = ibov_realizado.shift(-1)  # convenção do painel: retorno de t para t+1, indexado em t
    corte = datas[100]

    omega = covariancia.volatilidade_residual(retorno, ibov_futuro, pd.Index(["A", "B"]), corte)

    assert omega["A"] == pytest.approx(ruido[1:100].std(ddof=1), rel=0.05)
    assert omega["A"] < retorno["A"][retorno["A"].index < corte].std()
    futuro_alterado = retorno.copy()
    futuro_alterado[futuro_alterado.index.get_level_values("data") >= corte] = 9.9
    pd.testing.assert_series_equal(covariancia.volatilidade_residual(futuro_alterado, ibov_futuro, pd.Index(["A", "B"]), corte), omega)
