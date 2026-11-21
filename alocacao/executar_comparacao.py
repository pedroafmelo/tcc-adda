"""Passo 8 da Etapa 5: roda as 4 configs (Baseline/Structured/DSPy/Combined)
com e sem modulação de regime, na janela de avaliação 2022-mai/2026, e monta a
comparação final -- retorno acumulado, vol, Sharpe, drawdown e turnover,
brutos e líquidos de um custo de transação hipotético. Teto de concentração
por ativo fechado em 10% (ver conversa: 20% ainda deixava 60% da carteira em
3 nomes; 10% diversifica de forma mais realista sem descaracterizar a view
do BL). Ver .claude/etapa_5.md seção 5, passo 8."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from alocacao import backtest, covariancia, previsoes_finais
from mega_brain import painel

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
PESO_MAXIMO = 0.10

# Premissa de sensibilidade, não custo medido: 20 bps por perna (compra OU
# venda) é uma ordem de grandeza comum de custo de transação (corretagem +
# spread) pra ações líquidas na B3 -- não há dado de bid-ask/impacto no
# painel pra calibrar algo mais preciso.
CUSTO_BPS = 0.0020


def _serie_por_data(serie: pd.Series) -> dict:
    return {d.strftime("%Y-%m-%d"): round(float(v), 6) for d, v in serie.items()}


def _metricas(
    pesos: pd.DataFrame, retorno_futuro: pd.Series, cdi_mensal: pd.Series, inicio: str | None = None
) -> dict:
    """Métricas da carteira; com `inicio`, só a partir desse mês -- o giro é
    calculado na série inteira antes do recorte (o 1º mês do recorte paga o
    giro vindo do mês anterior)."""
    retorno_bruto = backtest.retorno_carteira(pesos, retorno_futuro)
    turnover = backtest.turnover_mensal(pesos)
    retorno_liquido = backtest.retorno_liquido_de_custo(retorno_bruto, turnover, CUSTO_BPS)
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


def _metricas_ibovespa(panel_df: pd.DataFrame, cdi_mensal: pd.Series, inicio: str | None = None) -> dict:
    ibov_futuro = painel.carregar_ibovespa()
    datas = pd.date_range(inicio or painel.JANELA_AVALIACAO[0], painel.JANELA_AVALIACAO[1], freq="MS")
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


def rodar(resultados_dir: Path = RESULTADOS_DIR, regime_resultados_dir: Path | None = None) -> dict:
    """`regime_resultados_dir` permite apontar pro regime v2 (IPCA defasado,
    ver Etapa 5) sem mudar o default -- ver alocacao/rodar_v2.py."""
    panel_df = painel.construir_painel()
    previsoes = previsoes_finais.gerar_previsoes(panel_df)
    retorno_futuro = covariancia.retorno_futuro_bruto(panel_df)
    cdi_mensal = panel_df["cdi"].groupby(level="data").first() / 100

    resultado = {}
    for nome_config, serie in previsoes.items():
        for com_regime in (False, True):
            pesos = backtest.run_backtest(
                serie, panel_df, com_regime, PESO_MAXIMO, regime_resultados_dir
            )
            chave = f"{nome_config}_{'com_regime' if com_regime else 'sem_regime'}"
            resultado[chave] = _metricas(pesos, retorno_futuro, cdi_mensal)
            m = resultado[chave]
            print(
                f"{chave}: acum={m['acumulado_bruto']:+.2%} (líq={m['acumulado_liquido']:+.2%}) "
                f"sharpe={m['sharpe_bruto']:+.2f} (líq={m['sharpe_liquido']:+.2f}) "
                f"dd={m['max_drawdown']:.2%} turnover={m['turnover_medio']:.2f}"
            )

    resultado["ibovespa"] = _metricas_ibovespa(panel_df, cdi_mensal)
    print(
        f"ibovespa: acum={resultado['ibovespa']['acumulado_bruto']:+.2%} "
        f"sharpe={resultado['ibovespa']['sharpe_bruto']:+.2f} "
        f"dd={resultado['ibovespa']['max_drawdown']:.2%}"
    )

    resultados_dir.mkdir(parents=True, exist_ok=True)
    with open(resultados_dir / "comparacao_final_etapa5.json", "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2, default=str)

    return resultado


if __name__ == "__main__":
    rodar()
