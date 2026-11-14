"""Consolidar e reunir os dados para a otimizacao"""

import pandas as pd
import numpy as np


def posterior_black_litterman(sigma: pd.DataFrame, pi: pd.Series, q: pd.Series, 
                              omega: pd.Series, tau: float) -> tuple[pd.Series, pd.DataFrame]:

    """Retorna (retorno_posterior, M) -- M e a covariancia do retorno
    posterior (precisa dela no passo 7, Markowitz).

    Formula: M = [(tau*Sigma)^-1 + diag(1/Omega espalhado)]^-1
             posterior = M @ [(tau*Sigma)^-1 @ Pi + (Q/Omega espalhado)]
    """

    tau_sigma_inv = np.linalg.inv(tau * sigma.values)
    precisao_views = (1 / omega).reindex(sigma.index, fill_value=0.0)
    q_sobre_omega = (q / omega).reindex(sigma.index, fill_value=0.0)

    m_inv = tau_sigma_inv + np.diag(precisao_views.values)
    m = np.linalg.inv(m_inv)

    posterior = m @ (tau_sigma_inv @ pi.values + q_sobre_omega.values)

    return pd.Series(posterior, index=sigma.index), pd.DataFrame(m, index=sigma.index, columns=sigma.index)