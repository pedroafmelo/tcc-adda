"""Otimizacao final de pesos via Mrkowitz (media-variuancia), usando
retorno/covariancia posteriores do Black-Litterman."""

import cvxpy as cp
import numpy as np
import pandas as pd


def otimizar_pesos(mu: pd.Series, sigma: pd.DataFrame, delta: float,
                   peso_maximo: float = 1.0) -> pd.Series:
    """w* que maximiza U(w) = w'mu - (delta/2)*w'Sigma*w, sujeito a
    soma(w) = 1 e 0 <= w_i <= peso_maximo (long-only, 100% investido).

    Resolvido como programa quadrático exato (cvxpy). Correção (2026-11-21): o
    SLSQP parava longe do ótimo -- e reportava sucesso -- quando a covariância
    tem direções de risco quase zero (superfície de utilidade quase plana)."""
    n = len(mu)
    matriz = (sigma.values + sigma.values.T) / 2  # simetria numérica exata
    w = cp.Variable(n)
    utilidade = mu.values @ w - (delta / 2) * cp.quad_form(w, cp.psd_wrap(matriz))
    problema = cp.Problem(cp.Maximize(utilidade), [cp.sum(w) == 1, w >= 0, w <= peso_maximo])
    problema.solve(solver="OSQP")  # explícito: é o que o cvxpy escolhia por padrão na v6
    if problema.status not in ("optimal", "optimal_inaccurate"):
        raise RuntimeError(f"Otimização de Markowitz falhou: status {problema.status}")
    return pd.Series(np.clip(w.value, 0, None), index=mu.index)
