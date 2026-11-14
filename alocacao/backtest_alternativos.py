"""
Camada de comparação para a nossa otimização, realizando o backtest das estratégias 
de outras formas de otimização para comparar.
"""

from alocacao import covariancia
import riskfolio as rp
from mega_brain import painel
import pandas as pd
import numpy as np
from typing import Literal


panel_df = painel.construir_painel()
retornos = covariancia.retorno_realizado(panel_df)
retorno_ibov = painel.carregar_ibovespa().shift(1)

model = "Classic"
rm = "MV"
upperlng = 0.1 # mesma restricao da nossa otimizacao

OPT_TYPES = ["max_ret", "min_risk", "max_sharpe"]


def min_risk(retorno_realizado: pd.DataFrame, retorno_ibov: pd.Series):

    model_risk = rp.Portfolio(returns=retorno_realizado)
    model_risk.mu = retorno_realizado.mean().to_frame().T
    model_risk.cov = retorno_realizado.cov()
    obj_return = "MinRisk"
    model_risk.lowerret = retorno_ibov.mean()
    bound_limits_a, bound_limits_b = bound_limits(retorno_realizado)
    model_risk.ainequality = bound_limits_a
    model_risk.binequality = bound_limits_b

    w_risk = model_risk.optimization(
        model = model,
        rm=rm,
        obj=obj_return
    )

    return w_risk



def max_ret(retorno_realizado: pd.DataFrame, retorno_ibov: pd.Series):

    model_ret = rp.Portfolio(returns=retorno_realizado)
    model_ret.mu = retorno_realizado.mean().to_frame().T
    model_ret.cov = retorno_realizado.cov()
    obj_return = "MaxRet"
    model_ret.upperdev = retorno_ibov.std()
    bound_limits_a, bound_limits_b = bound_limits(retorno_realizado)
    model_ret.ainequality = bound_limits_a
    model_ret.binequality = bound_limits_b

    w_ret = model_ret.optimization(
        model = model,
        rm=rm,
        obj=obj_return
    )

    return w_ret


def max_sharpe(retorno_realizado: pd.DataFrame, 
             cdi_mensal: pd.Series):

    rf = cdi_mensal.mean()

    model_sharpe = rp.Portfolio(returns=retorno_realizado)
    model_sharpe.mu = retorno_realizado.mean().to_frame().T
    model_sharpe.cov = retorno_realizado.cov()
    obj_return = "Sharpe"
    bound_limits_a, bound_limits_b = bound_limits(retorno_realizado)
    model_sharpe.ainequality = bound_limits_a
    model_sharpe.binequality = bound_limits_b

    w_sharpe = model_sharpe.optimization(
        model = model,
        rm=rm,
        rf = rf,
        obj=obj_return
    )

    return w_sharpe


def bound_limits(retorno_wide):

    asset_classes = pd.DataFrame({"Assets": retorno_wide.columns.tolist()})

    constraints = pd.DataFrame({
        "Disabled": [False],
        "Type": ["All Assets"],
        "Set": [""],
        "Position": [""],
        "Sign": ["<="],
        "Weight": [0.10],
        "Type Relative": [""],
        "Relative Set": [""],
        "Relative": [""],
        "Factor": [""],
    })

    A, B = rp.assets_constraints(constraints, asset_classes)

    return A, B


def pesos_do_mes_mv(retorno_realizado, cdi_mensal, data_corte, 
                    type: Literal["max_ret", "min_risk", "max_sharpe"]):

    if type not in OPT_TYPES:
        raise ValueError(f"Escolha um dos tipos possíveis de otimização: {OPT_TYPES}")

    cdi_valido = cdi_mensal[cdi_mensal.index < data_corte]
    ibov_valido = retorno_ibov[retorno_ibov.index < data_corte]
    membros_investiveis = covariancia.membros_investiveis(panel_df, retorno_realizado,
                                                          data_corte)
    retorno_valido = retorno_realizado[retorno_realizado.index.get_level_values("data") < data_corte].unstack(level="ativo")[membros_investiveis]

    if type == "max_sharpe":
        opt_w = max_sharpe(retorno_valido, cdi_valido)
    elif type == "max_ret":
        opt_w = max_ret(retorno_valido, ibov_valido)
    else:
        opt_w = min_risk(retorno_valido, ibov_valido)

    return opt_w["weights"] if opt_w is not None else None


def pesos_equal_weighted(retorno_realizado, data_corte: pd.Timestamp):

    membros_elegiveis = covariancia.membros_investiveis(panel_df, retorno_realizado, data_corte)

    return pd.Series(1 / len(membros_elegiveis), index=membros_elegiveis)


def run_alternativos_bt(type):

    datas = pd.date_range(*painel.JANELA_AVALIACAO, freq="MS")
    cdi_mensal = panel_df["cdi"].groupby(level="data").first() / 100

    pesos_mensais = {}
    for data_corte in datas:
        pesos_mensais[data_corte] = pesos_do_mes_mv(retornos, cdi_mensal, 
                                                    data_corte, type)

    return pd.DataFrame(pesos_mensais).T.fillna(0)


def run_ew_bt():

    datas = pd.date_range(*painel.JANELA_AVALIACAO, freq="MS")

    pesos_mensais = {}
    for data_corte in datas:
        pesos_mensais[data_corte] = pesos_equal_weighted(retornos, data_corte)

    return pd.DataFrame(pesos_mensais).T.fillna(0)