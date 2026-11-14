"""Otimizacao final de pesos via Mrkowitz (media-variuancia), usando
retorno/covariancia posteriores do Black-Litterman."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def otimizar_pesos(mu: pd.Series, sigma_total: pd.DataFrame, delta: float,
                   peso_maximo: float = 1.0) -> pd.Series:
    """w* que maximiza U(w) = w'mu - (delta/2)*w'Sigma_total*w, sujeito a
    soma(w) = 1 e w_i >= 0 (long-only, 100% investido)."""

    n = len(mu)

    def utilidade_negativa(w):

        ret_esp = w @ mu.values
        var = w @ sigma_total.values @ w

        return -(ret_esp - (delta/2) * var)

    restricoes = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    limites = [(0, peso_maximo)] * n
    w0 = np.full(n, 1 / n)

    resultado = minimize(
        utilidade_negativa, w0, method="SLSQP",
        constraints=restricoes, bounds=limites
    )

    return pd.Series(resultado.x, index=mu.index)