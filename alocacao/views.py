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

