"""Alocacoes finais mes a mes para a definicao 
do portfolio em cada mes"""

import pandas as pd
import numpy as np

from alocacao import covariancia, views, black_litterman, markowitz, regime as regime_mod
from regime import consulta
from mega_brain import painel


def pesos_do_mes(previsoes, panel_df, retorno_realizado,
                 ibov_futuro, data_corte, com_regime, peso_maximo,
                 regime_resultados_dir=None, ic=None):

    membros = covariancia.membros_investiveis(panel_df, retorno_realizado, data_corte)
    sigma = covariancia.matriz_covariancia(retorno_realizado, panel_df, data_corte)
    pesos_mkt = covariancia.pesos_mercado(panel_df, data_corte, retorno_realizado)
    delta = covariancia.delta_mercado(ibov_futuro, panel_df, data_corte)
    pi = covariancia.prior_equilibrio(sigma, pesos_mkt, delta)

    # ic=None: previsão crua como view; com ic: views calibradas (Grinold & Kahn)
    if ic is None:
        q = views.views_do_mes(previsoes, data_corte, membros)
    else:
        q = views.views_calibradas(previsoes, data_corte, membros, sigma, pi, ic)
    omega = views.omega_das_views(sigma, q)

    if com_regime == False:
        fator = 1
    else:
        regime = consulta.regime_em(data_corte, resultados_dir=regime_resultados_dir)
        fator = regime_mod.fator_regime(regime)

    posterior, _ = black_litterman.posterior_black_litterman(sigma, pi, q, omega * fator, tau=views.TAU)

    # otimiza com Sigma, não Sigma+M (Idzorek, 2005): sem views o ótimo é
    # exatamente a carteira de mercado; com Sigma+M ele soma 1/(1+tau) e a
    # restrição de 100% investido completa o resto de forma distorcida
    pesos = markowitz.otimizar_pesos(posterior, sigma, delta * fator, peso_maximo)

    return pesos


def run_backtest(previsoes, panel_df, com_regime, peso_maximo, regime_resultados_dir=None, ic=None):
    """Roda pesos_do_mes de forma iterativa, entre 2022-mai/2026, devolvendo
    um DataFrame (data x ativo) com o peso de cada ativo do mes (0 onde nao
    tem peso). `regime_resultados_dir` permite apontar pra uma versão
    alternativa do regime (ex: regime/resultados_v2/, com IPCA defasado)."""

    retorno_realizado = covariancia.retorno_realizado(panel_df)
    ibov_futuro = painel.carregar_ibovespa()

    datas = pd.date_range(*painel.JANELA_AVALIACAO, freq="MS")

    pesos_mensais = {}
    for data_corte in datas:
        pesos_mensais[data_corte] = pesos_do_mes(previsoes, panel_df, retorno_realizado,
                                                 ibov_futuro, data_corte, com_regime,
                                                 peso_maximo, regime_resultados_dir, ic)

    return pd.DataFrame(pesos_mensais).T.fillna(0.0)


def retorno_carteira(pesos: pd.DataFrame, retorno_futuro: pd.Series) -> pd.Series:
    """Retorno mensal da carteira: peso de cada ativo em 'data_corte' x
    o retorno futuro desse ativo (t -> t+1) -- retorno_futuro já vem de
    covariancia.retorno_futuro_bruto, então já está na convenção certa."""

    retorno_largo = retorno_futuro.unstack(level="ativo")
    retorno_alinhado = retorno_largo.reindex(index=pesos.index, columns=pesos.columns)

    return (pesos * retorno_alinhado).sum(axis=1)


def turnover_mensal(pesos: pd.DataFrame) -> pd.Series:
    """Turnover de cada mês em UMA perna (convenção de mercado): ½·Σ|Δpeso|
    entre um mês e o anterior -- a fração da carteira que foi girada (vender
    30% e comprar 30% = turnover 0,30). Primeiro mês fica NaN (não há peso do
    mês anterior pra comparar)."""

    return pesos.diff().abs().sum(axis=1, min_count=1) / 2


def sharpe_carteira(retorno: pd.Series, cdi_mensal: pd.Series) -> float:
    """Sharpe anualizado: (retorno médio - CDI médio) / desvio-padrão do
    retorno BRUTO da carteira, vezes sqrt(12) -- convenção decidida com o
    usuário (retorno bruto no acumulado/drawdown; excesso sobre CDI só no
    numerador do Sharpe, mesma referência de risk-free de
    covariancia.delta_mercado).

    `retorno` está na convenção "futura" (retorno[t] = t -> t+1, ver
    retorno_futuro_bruto), mas `cdi_mensal[t]` é o CDI acumulado DENTRO do
    mês t (mesma convenção "passada" de retorno_realizado) -- por isso o
    shift(-1): o CDI que cobre o mesmo período de retorno[t] é o acumulado
    dentro do mês t+1, não o de dentro do próprio mês t."""

    cdi_alinhado = cdi_mensal.shift(-1).reindex(retorno.index)
    excedente = retorno - cdi_alinhado

    return excedente.mean() / retorno.std() * np.sqrt(12)


def drawdown_maximo(retorno: pd.Series) -> float:
    """Maior queda peak-to-trough do retorno acumulado da carteira (negativo
    ou zero; ex: -0,20 = pior queda de 20% do pico)."""

    acumulado = (1 + retorno).cumprod()
    drawdown = acumulado / acumulado.cummax() - 1

    return drawdown.min()


def retorno_liquido_de_custo(
    retorno_bruto: pd.Series, turnover: pd.Series, custo_bps: float
) -> pd.Series:
    """Desconta custo de transação do retorno bruto: `custo_bps` (ex: 0,0020
    = 20 bps) é cobrado em CADA perna -- o valor negociado é Σ|Δpeso| =
    2 × turnover de uma perna (venda + compra).
    Simplificação deliberada: custo fixo por real girado, sem impacto de
    mercado nem custo diferente por ativo (não há dado de bid-ask/impacto no
    painel) -- serve como teste de sensibilidade, não modelo de custo real."""

    custo = 2 * turnover.fillna(0.0) * custo_bps

    return retorno_bruto - custo