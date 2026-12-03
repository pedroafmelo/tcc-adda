"""Arquivo dedicado à construção da matriz de covariância dos retornos,
usada tanto no prior de equilíbrio do Black-Litterman quanto na otimização
de Markowitz ao final."""

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf

from mega_brain import painel

VOLUME_MINIMO = 50_000
# Menor autovalor admitido na matriz de CORRELAÇÃO projetada (escala 0–1).
PISO_AUTOVALOR = 1e-4
# Meses da janela comum usada só para estimar a intensidade de Ledoit-Wolf.
JANELA_LEDOIT_WOLF = 60


def retorno_realizado(panel: pd.DataFrame, volume_minimo: float = VOLUME_MINIMO) -> pd.Series:
    """Retorno mensal realizado por ativo (t-1 -> t, sem look ahead); NaN quando o
    volume financeiro do mês anterior ficou abaixo de `volume_minimo` (liquidez)."""

    ret_real = (
        panel["preco"].groupby(level="ativo").pct_change()
        .rename("retorno_realizado")
    )


    volume_anterior = panel["volume_financeiro"].groupby(level="ativo").shift(1)

    ret_real[volume_anterior < volume_minimo] = float("nan")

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


def matriz_covariancia(retorno: pd.Series, panel: pd.DataFrame, data_corte: pd.Timestamp, minimo_meses: int = 24) -> pd.DataFrame:
    """Sigma (ativo x ativo), estimada com retorno_realizado de todos os 
    meses < data_corte, restrita aos ativos que sao membros reais do IBOV
    em data_corte (peso_ibov nao-nulo nesse mes)."""

    membros_ibov = membros_investiveis(panel, retorno, data_corte, minimo_meses)

    retorno_historico = (
        retorno[
            retorno.index.get_level_values("data") < data_corte
        ]
    )

    matriz_larga = retorno_historico.unstack(level="ativo")
    matriz_larga = matriz_larga[membros_ibov]

    # par a par, cada par usa o histórico que tem em comum (IPOs, troca de
    # ticker, filtro de liquidez) -> a matriz pode sair incoerente (autovalor
    # negativo = "carteira com risco negativo", que o otimizador explora)
    valida = projetar_semidefinida(matriz_larga.cov())
    # encolhimento: sem ele, a matriz fica mal-condicionada (84 ativos, históricos
    # curtos) e um ajuste pequeno de peso se espalha pela carteira inteira
    janela = matriz_larga.iloc[-JANELA_LEDOIT_WOLF:].dropna(axis=1)
    return encolher_correlacoes(valida, intensidade_ledoit_wolf(janela))


def intensidade_ledoit_wolf(janela: pd.DataFrame) -> float:
    """Intensidade ótima de Ledoit & Wolf (2004) para encolher as correlações
    em direção à identidade, estimada nos retornos padronizados de uma janela
    comum (ativos com histórico completo nela) -- vem dos dados, não é escolhida.
    Sem dados para estimar (menos de 2 ativos ou 12 meses), não encolhe."""
    if janela.shape[1] < 2 or janela.shape[0] < 12:
        return 0.0
    padronizados = (janela - janela.mean()) / janela.std()
    return float(LedoitWolf(assume_centered=True).fit(padronizados.values).shrinkage_)


def encolher_correlacoes(cov: pd.DataFrame, intensidade: float) -> pd.DataFrame:
    """(1 - a)·Correlação + a·Identidade, mantendo a variância de cada ativo.
    Combinação convexa de matrizes positivas: continua válida e fica bem
    condicionada."""
    desvio = np.sqrt(np.diag(cov.values))
    correlacao = cov.values / np.outer(desvio, desvio)
    encolhida = (1 - intensidade) * correlacao + intensidade * np.eye(len(correlacao))
    return pd.DataFrame(encolhida * np.outer(desvio, desvio), index=cov.index, columns=cov.columns)


def projetar_semidefinida(cov: pd.DataFrame, piso: float = PISO_AUTOVALOR) -> pd.DataFrame:
    """Torna a covariância válida (positiva semidefinida) pelo método espectral
    de Rebonato & Jäckel (1999): na matriz de correlação, autovalores abaixo de
    `piso` sobem para `piso`, a diagonal é renormalizada para 1 e a matriz volta
    à escala de covariância com o desvio original de cada ativo -- a variância
    de cada ativo não muda; as correlações mudam o mínimo necessário. Matriz já
    válida (menor autovalor >= piso) volta intacta."""
    desvio = np.sqrt(np.diag(cov.values))
    correlacao = cov.values / np.outer(desvio, desvio)
    autovalores, autovetores = np.linalg.eigh(correlacao)
    if autovalores.min() >= piso:
        return cov
    correlacao = autovetores @ np.diag(np.maximum(autovalores, piso)) @ autovetores.T
    escala = np.sqrt(np.diag(correlacao))
    correlacao = correlacao / np.outer(escala, escala)
    return pd.DataFrame(correlacao * np.outer(desvio, desvio), index=cov.index, columns=cov.columns)


def pesos_mercado(panel: pd.DataFrame, data_corte: pd.Timestamp, retorno: pd.Series, minimo_meses: int = 24) -> pd.Series:
    """w_mkt: peso normalizado do ibov (soma 1) entre os membros reais
    do indice na data de corte"""

    fatia = panel.xs(data_corte, level="data")
    membros = membros_investiveis(panel, retorno, data_corte, minimo_meses)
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
    return delta_mercado_detalhado(retorno_ibov_futuro, panel, data_corte)[0]


def delta_mercado_detalhado(retorno_ibov_futuro: pd.Series, panel: pd.DataFrame, data_corte: pd.Timestamp,
                            contingencia: float = 2.5) -> tuple[float, float, bool]:
    """(δ usado, δ implícito, usou a contingência?) -- mesmo cálculo de
    `delta_mercado`, com o δ de contingência parametrizável."""
    retorno_ibov_realizado = retorno_ibov_futuro.shift(1)
    retorno_hist = retorno_ibov_realizado[retorno_ibov_realizado.index < data_corte]
    cdi_mensal = panel["cdi"].groupby(level="data").first()
    cdi_hist = cdi_mensal[cdi_mensal.index < data_corte] / 100

    delta = (retorno_hist - cdi_hist).mean() / retorno_hist.var()

    return (delta, delta, False) if delta > 0 else (contingencia, delta, True)


def volatilidade_residual(retorno: pd.Series, retorno_ibov_futuro: pd.Series, ativos: pd.Index,
                          data_corte: pd.Timestamp) -> pd.Series:
    """Risco residual de cada ativo (o ω de Grinold e Kahn): desvio-padrão do resíduo
    da regressão do retorno mensal do ativo no do Ibovespa (β por MQO), com os meses
    < data_corte que os dois têm em comum -- o mesmo histórico expansivo de Σ, cuja
    diagonal dá a volatilidade total."""
    retorno_ibov_realizado = retorno_ibov_futuro.shift(1)  # mesma convenção de delta_mercado_detalhado
    historico = retorno[retorno.index.get_level_values("data") < data_corte].unstack(level="ativo")
    mercado = retorno_ibov_realizado.reindex(historico.index)

    def omega(serie: pd.Series) -> float:
        par = pd.concat([serie, mercado], axis=1).dropna()
        y, x = par.iloc[:, 0], par.iloc[:, 1]
        return (y - y.cov(x) / x.var() * x).std()

    return historico.reindex(columns=ativos).apply(omega)


def prior_equilibrio(sigma: pd.DataFrame, pesos_mkt: pd.Series, delta: float) -> pd.Series:
    """Pi = delta * Sigma * w_mkt -- retorno de equilibrio implicito por
    ativo, via reverse-optimization."""

    pi = sigma.dot(pesos_mkt) * delta

    return pi