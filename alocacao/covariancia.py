"""Arquivo dedicado à construção da matriz de covariância dos retornos,
usada tanto no prior de equilíbrio do Black-Litterman quanto na otimização
de Markowitz ao final."""

import pandas as pd
from mega_brain import painel

VOLUME_MINIMO = 50_000


def retorno_realizado(panel: pd.DataFrame) -> pd.Series:
    """Retorno mensal realizado por ativo (t-1 -> t, sem look ahead)."""

    ret_real = (
        panel["preco"].groupby(level="ativo").pct_change()
        .rename("retorno_realizado")
    )


    volume_anterior = panel["volume_financeiro"].groupby(level="ativo").shift(1)

    ret_real[volume_anterior < VOLUME_MINIMO] = float("nan")

    return ret_real


def retorno_futuro_bruto(panel: pd.DataFrame) -> pd.Series:
    """Retorno mensal bruto por ativo (t -> t+1, sem subtrair bench)
    usado só pra medir quanto a carteira formada no tempo t de fato
    rendeu, nunca para estimar parâmetros do BL."""

    ret_fut = panel["preco"].groupby(level="ativo").transform(lambda x: x.shift(-1) / x - 1)

    return ret_fut.rename("retorno_futuro_bruto")


def membros_investiveis(panel: pd.DataFrame, retorno: pd.Series, data_corte: pd.Timestamp, minimo_meses: int = 24) -> pd.Index:
    """Membros reais do Ibov em data_corte que TAMBEM tem pelo menos
    `minimo_meses` de retorno_realizado antes de data_corte -- evita
    covariancia indefinida (NaN) por falta de historico (ex: IPO recente)."""
    fatia = panel.xs(data_corte, level="data")
    membros = fatia["peso_ibov"].dropna().index

    retorno_historico = retorno[retorno.index.get_level_values("data") < data_corte]
    n_obs = retorno_historico.groupby(level="ativo").apply(lambda s: s.notna().sum())

    membros_com_historico = n_obs[n_obs >= minimo_meses].index
    return membros.intersection(membros_com_historico)


def matriz_covariancia(retorno: pd.Series, panel: pd.DataFrame, data_corte: pd.Timestamp) -> pd.DataFrame:
    """Sigma (ativo x ativo), estimada com retorno_realizado de todos os 
    meses < data_corte, restrita aos ativos que sao membros reais do IBOV
    em data_corte (peso_ibov nao-nulo nesse mes)."""

    membros_ibov = membros_investiveis(panel, retorno, data_corte)

    retorno_historico = (
        retorno[
            retorno.index.get_level_values("data") < data_corte
        ]
    )

    matriz_larga = retorno_historico.unstack(level="ativo")
    matriz_larga = matriz_larga[membros_ibov]

    return matriz_larga.cov()


def pesos_mercado(panel: pd.DataFrame, data_corte: pd.Timestamp, retorno: pd.Series) -> pd.Series:
    """w_mkt: peso normalizado do ibov (soma 1) entre os membros reais
    do indice na data de corte"""

    fatia = panel.xs(data_corte, level="data")
    membros = membros_investiveis(panel, retorno, data_corte)
    peso_membros = fatia.loc[membros, "peso_ibov"]

    pesos_normalizados = (
        peso_membros.dropna() / peso_membros.sum()
    )

    return pesos_normalizados


def delta_mercado(retorno_ibov_futuro: pd.Series, panel: pd.DataFrame, data_corte: pd.Timestamp) -> float:
    """
    delta implicito: (retorno medio do Ibovespa - CDI) / variancia do
    Ibovespa, so com meses < data_corte (expansivo, sem look-ahead).
    retorno_ibov_futuro = painel.carregar_ibovespa() (convencao 'futuro' --
    corrigida aqui dentro com .shift(1)).


    Como em muitos meses analisados o CDI ultrapassou o ibov, em muitos casos
    o nosso delta fica negativo, o que está estruturalmente errôneo.
    Com isso, quando isso acontece, temos o fallback para o valor de ref
    da literatura, que é de 2,5

    """

    retorno_ibov_realizado = retorno_ibov_futuro.shift(1)
    retorno_hist = retorno_ibov_realizado[
        retorno_ibov_realizado.index < data_corte
    ]

    cdi_mensal = panel["cdi"].groupby(level="data").first()
    cdi_hist = cdi_mensal[cdi_mensal.index < data_corte] / 100

    delta = (retorno_hist - cdi_hist).mean() / retorno_hist.var()

    return delta if delta > 0 else 2.5


def prior_equilibrio(sigma: pd.DataFrame, pesos_mkt: pd.Series, delta: float) -> pd.Series:
    """Pi = delta * Sigma * w_mkt -- retorno de equilibrio implicito por
    ativo, via reverse-optimization."""

    pi = sigma.dot(pesos_mkt) * delta

    return pi