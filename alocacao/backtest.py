"""Alocacoes finais mes a mes para a definicao
do portfolio em cada mes"""

from dataclasses import dataclass, field, replace
from typing import Callable

import pandas as pd
import numpy as np

from alocacao import covariancia, views, black_litterman, markowitz, regime as regime_mod
from alocacao.parametros import ParametrosAlocacao
from regime import consulta
from mega_brain import painel


@dataclass
class ResultadoMes:
    """Tudo o que a alocação de um mês decidiu -- usado pelo allocate, pelo PDF e
    pelo dashboard. `pesos` é o que o backtest guarda."""
    data: pd.Timestamp
    pesos: pd.Series
    pesos_mercado: pd.Series  # benchmark: Ibov renormalizado entre os investíveis
    regime: int | None  # None = sem modulação por regime
    fator: float
    views: pd.Series  # Q (retorno esperado das views); vazia = sem views
    previsoes: pd.Series  # score do modelo no mês, entre os investíveis
    pi: pd.Series
    delta: float  # δ usado
    delta_implicito: float
    contingencia: bool  # True se o δ implícito saiu <= 0 e entrou o de contingência
    ic: float | None
    excluidos_liquidez: list[str] = field(default_factory=list)
    excluidos_historico: list[str] = field(default_factory=list)


def _excluidos(panel_df, retorno_realizado, data_corte, membros, minimo_meses) -> tuple[list[str], list[str]]:
    """Membros do Ibov no mês que ficaram de fora: por liquidez (teriam histórico
    suficiente sem o filtro de volume) ou por histórico curto."""
    no_indice = panel_df.xs(data_corte, level="data")["peso_ibov"].dropna().index
    fora = no_indice.difference(membros)
    if fora.empty:
        return [], []
    bruto = panel_df["preco"].groupby(level="ativo").pct_change()
    antes = bruto.index.get_level_values("data") < data_corte
    n_sem_filtro = bruto[antes].groupby(level="ativo").count().reindex(fora, fill_value=0)
    liquidez = sorted(n_sem_filtro[n_sem_filtro >= minimo_meses].index)
    return liquidez, sorted(fora.difference(liquidez))


def detalhar_mes(previsoes, panel_df, retorno_realizado, ibov_futuro, data_corte,
                 regime: int | None, ic, params: ParametrosAlocacao | None = None) -> ResultadoMes:
    """Black-Litterman + Markowitz de um mês. `regime`: 0 calmo, 1 estresse,
    None sem modulação. `ic`: None = previsão crua como view; número = views
    calibradas (Grinold & Kahn; IC <= 0 -> sem views)."""
    params = params or ParametrosAlocacao()
    minimo = params.historico_minimo_meses
    membros = covariancia.membros_investiveis(panel_df, retorno_realizado, data_corte, minimo)
    if len(membros) * params.teto_por_ativo < 1 - 1e-12:
        raise ValueError(
            f"{data_corte:%Y-%m}: teto por ativo de {params.teto_por_ativo:.2%} com {len(membros)} ativos "
            f"investíveis não permite investir 100% (precisa de teto >= {1 / max(len(membros), 1):.2%})"
        )
    sigma = covariancia.matriz_covariancia(retorno_realizado, panel_df, data_corte, minimo)
    pesos_mkt = covariancia.pesos_mercado(panel_df, data_corte, retorno_realizado, minimo)
    delta, delta_implicito, contingencia = covariancia.delta_mercado_detalhado(
        ibov_futuro, panel_df, data_corte, params.delta_contingencia)
    pi = covariancia.prior_equilibrio(sigma, pesos_mkt, delta)

    # ic=None: previsão crua como view; com ic: views calibradas (Grinold & Kahn)
    if ic is None:
        q = views.views_do_mes(previsoes, data_corte, membros)
    else:
        volatilidade = None  # None = total (raiz da diagonal de Σ, oficial)
        if params.volatilidade_views == "residual" and ic > 0:  # sem IC positivo não há view: não calcula
            volatilidade = covariancia.volatilidade_residual(retorno_realizado, ibov_futuro, sigma.index, data_corte)
        q = views.views_calibradas(previsoes, data_corte, membros, sigma, pi, ic, volatilidade)
    omega = views.omega_das_views(sigma, q, params.tau)

    fator = 1 if regime is None else regime_mod.fator_regime(regime, params.g_regime)

    fator_omega = fator if params.regime_no_omega else 1
    fator_delta = fator if params.regime_no_delta else 1
    posterior, _ = black_litterman.posterior_black_litterman(sigma, pi, q, omega * fator_omega, tau=params.tau)

    # otimiza com Sigma, não Sigma+M (Idzorek, 2005): sem views o ótimo é
    # exatamente a carteira de mercado; com Sigma+M ele soma 1/(1+tau) e a
    # restrição de 100% investido completa o resto de forma distorcida
    pesos = markowitz.otimizar_pesos(posterior, sigma, delta * fator_delta, params.teto_por_ativo)

    if previsoes is None:
        scores = pd.Series(dtype=float)
    else:
        mes = previsoes[previsoes.index.get_level_values("data") == data_corte].droplevel("data")
        scores = mes[mes.index.intersection(membros)]
    liquidez, historico = _excluidos(panel_df, retorno_realizado, data_corte, membros, minimo)
    return ResultadoMes(data_corte, pesos, pesos_mkt, regime, float(fator), q, scores, pi, float(delta),
                        float(delta_implicito), contingencia, ic, liquidez, historico)


def pesos_do_mes(previsoes, panel_df, retorno_realizado,
                 ibov_futuro, data_corte, com_regime, peso_maximo,
                 regime_resultados_dir=None, ic=None, params: ParametrosAlocacao | None = None):
    """Pesos de um mês (atalho de `detalhar_mes`, com o regime lido do JSON oficial).
    `peso_maximo` tem precedência sobre `params.teto_por_ativo` (compatibilidade)."""
    params = replace(params or ParametrosAlocacao(), teto_por_ativo=peso_maximo)
    regime = consulta.regime_em(data_corte, resultados_dir=regime_resultados_dir) if com_regime else None
    return detalhar_mes(previsoes, panel_df, retorno_realizado, ibov_futuro, data_corte, regime, ic, params).pesos


def run_backtest(previsoes, panel_df, com_regime, peso_maximo=None, regime_resultados_dir=None, ic=None,
                 params: ParametrosAlocacao | None = None,
                 regime_fn: Callable[[pd.Timestamp], int] | None = None,
                 datas=None):
    """Roda a alocação mês a mês (padrão: painel.JANELA_AVALIACAO), devolvendo
    um DataFrame (data x ativo) com o peso de cada ativo do mes (0 onde nao
    tem peso). `regime_resultados_dir` permite apontar pra uma versão
    alternativa do regime (ex: regime/resultados_v2/, com IPCA defasado);
    `regime_fn(data) -> 0|1` substitui a leitura do JSON (ex.: SJM persistido).
    `peso_maximo`, se dado, tem precedência sobre `params.teto_por_ativo`."""
    params = params or ParametrosAlocacao()
    if peso_maximo is not None:
        params = replace(params, teto_por_ativo=peso_maximo)
    if regime_fn is None:
        regime_fn = lambda data: consulta.regime_em(data, resultados_dir=regime_resultados_dir)

    retorno_realizado = covariancia.retorno_realizado(panel_df, params.volume_minimo)
    ibov_futuro = painel.carregar_ibovespa()

    if datas is None:
        datas = pd.date_range(*painel.JANELA_AVALIACAO, freq="MS")

    pesos_mensais = {}
    for data_corte in datas:
        regime = regime_fn(data_corte) if com_regime else None
        pesos_mensais[data_corte] = detalhar_mes(previsoes, panel_df, retorno_realizado, ibov_futuro,
                                                 data_corte, regime, ic, params).pesos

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