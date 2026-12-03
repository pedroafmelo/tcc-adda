"""
Resolve as views geradas pelos modelos de IA
"""

import pandas as pd
import numpy as np

TAU = .05


def views_do_mes(previsoes: pd.Series, data_corte: pd.Timestamp, membros: pd.Index) -> pd.Series:
    """Q: previsao do modelo de retorno para data_corte, restrira aos ativos
    que sao (a) investiveis nesse mes (mesmo criterio de Sigma/w_mkt) e (b)
    tem previsao do modelo nesse mes -- P e a identidade implicita, 
    restrita a esse subconjunto."""

    previsoes_mes = previsoes.xs(data_corte, level="data")
    ativos_com_view = previsoes_mes.index.intersection(membros)

    return previsoes_mes[ativos_com_view]


def omega_das_views(sigma: pd.DataFrame, q: pd.Series, tau: float = TAU) -> pd.Series:
    """Omega (so adicional, como Series): incerteza de cada view = tau *
    variancia do proprio ativo (Sigma_ii), restrita aos ativos que tem view
    em `q` -- simplificacao valida pq P e sempre identidade (views 
    absolutas, sem combinacao entre ativos)."""

    variancias = pd.Series(np.diag(sigma), index=sigma.index)
    return tau * variancias.loc[q.index]



def views_calibradas(
    previsoes: pd.Series,
    data_corte: pd.Timestamp,
    membros: pd.Index,
    sigma: pd.DataFrame,
    pi: pd.Series,
    ic: float,
    volatilidade: pd.Series | None = None,
) -> pd.Series:
    """Views calibradas (Grinold & Kahn): Q = Π + IC · σ_i · z_i.

    z_i é o z-score cross-sectional da previsão do modelo no mês (entre os
    ativos com view) -- descarta o nível e a escala crus da previsão, que não
    são retornos esperados calibrados (um modelo pode ordenar bem e errar o
    número). σ_i = `volatilidade` do ativo; None = volatilidade total (raiz da
    diagonal de Sigma, oficial). IC = IC de
    validação do modelo (<= 2021). Sem informação aproveitável -- IC <= 0 ou
    indefinido, ou previsão sem dispersão no mês -- não há view NENHUMA: uma
    view igual ao prior ainda reduziria a incerteza dos ativos com previsão e
    inclinaria a carteira na direção deles."""
    sem_views = pd.Series(dtype=float)
    if not np.isfinite(ic) or ic <= 0:
        return sem_views
    brutas = views_do_mes(previsoes, data_corte, membros)
    desvio = brutas.std()
    if not np.isfinite(desvio) or desvio < 1e-12:  # 0 "de verdade" vira ~1e-17 em ponto flutuante
        return sem_views
    z = (brutas - brutas.mean()) / desvio
    if volatilidade is None:
        volatilidade = pd.Series(np.sqrt(np.diag(sigma)), index=sigma.index)
    return pi.loc[brutas.index] + ic * volatilidade.loc[brutas.index] * z
