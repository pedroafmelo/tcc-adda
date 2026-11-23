"""Métricas de carteira usadas pelo backtest oficial (run_backtest.py) e pelas
ablações: retorno acumulado, vol, Sharpe, drawdown e turnover, brutos e líquidos
do custo de transação (20 bps por perna), na janela inteira ou num subperíodo."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alocacao import backtest
from mega_brain import painel


# Premissa de sensibilidade, não custo medido: 20 bps por perna (compra OU
# venda) é uma ordem de grandeza comum de custo de transação (corretagem +
# spread) pra ações líquidas na B3 -- não há dado de bid-ask/impacto no
# painel pra calibrar algo mais preciso.
CUSTO_BPS = 0.0020


def _serie_por_data(serie: pd.Series) -> dict:
    return {d.strftime("%Y-%m-%d"): round(float(v), 6) for d, v in serie.items()}


def _metricas(
    pesos: pd.DataFrame, retorno_futuro: pd.Series, cdi_mensal: pd.Series, inicio: str | None = None,
    custo_bps: float = CUSTO_BPS,
) -> dict:
    """Métricas da carteira; com `inicio`, só a partir desse mês -- o giro é
    calculado na série inteira antes do recorte (o 1º mês do recorte paga o
    giro vindo do mês anterior)."""
    retorno_bruto = backtest.retorno_carteira(pesos, retorno_futuro)
    turnover = backtest.turnover_mensal(pesos)
    retorno_liquido = backtest.retorno_liquido_de_custo(retorno_bruto, turnover, custo_bps)
    if inicio is not None:
        retorno_bruto, turnover, retorno_liquido = (
            serie.loc[inicio:] for serie in (retorno_bruto, turnover, retorno_liquido)
        )

    return {
        "acumulado_bruto": float((1 + retorno_bruto).prod() - 1),
        "acumulado_liquido": float((1 + retorno_liquido).prod() - 1),
        "retorno_bruto_medio_anualizado": float((1 + retorno_bruto.mean()) ** 12) - 1,
        "retorno_liq_medio_anualizado": float((1 + retorno_liquido.mean()) ** 12) - 1,
        "vol_anualizada": float(retorno_bruto.std() * np.sqrt(12)),
        "sharpe_bruto": float(backtest.sharpe_carteira(retorno_bruto, cdi_mensal)),
        "sharpe_liquido": float(backtest.sharpe_carteira(retorno_liquido, cdi_mensal)),
        "max_drawdown": float(backtest.drawdown_maximo(retorno_bruto)),
        "turnover_medio": float(turnover.mean()),
        "retorno_mensal": _serie_por_data(retorno_bruto),
    }


def _metricas_ibovespa(panel_df: pd.DataFrame, cdi_mensal: pd.Series, inicio: str | None = None,
                       janela: tuple[str, str] | None = None) -> dict:
    ibov_futuro = painel.carregar_ibovespa()
    janela = janela or painel.JANELA_AVALIACAO
    datas = pd.date_range(inicio or janela[0], janela[1], freq="MS")
    ret = ibov_futuro.reindex(datas)

    return {
        "acumulado_bruto": float((1 + ret).prod() - 1),
        "acumulado_liquido": None,
        "retorno_bruto_medio_anualizado": float((1 + ret.mean()) ** 12) - 1,
        "retorno_liq_medio_anualizado": None,
        "vol_mensal": float(ret.std()),
        "sharpe_bruto": float(backtest.sharpe_carteira(ret, cdi_mensal)),
        "sharpe_liquido": None,
        "max_drawdown": float(backtest.drawdown_maximo(ret)),
        "turnover_medio": None,
        "retorno_mensal": _serie_por_data(ret),
    }
