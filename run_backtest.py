"""Execucao da pipeline do backtest -- monta a tabela comparativa final:
estrategias BL (4 configs x com/sem regime) x mean-variance tradicional
(min_risk/max_ret/max_sharpe, alocacao/backtest_alternativos.py) x
equal-weighted x Ibovespa. Salva tudo em JSON pra montar o relatorio."""

import json
from pathlib import Path

from alocacao import backtest, backtest_alternativos, covariancia, executar_comparacao, previsoes_finais
from mega_brain import painel

ROOT = Path(__file__).resolve().parent
REGIME_V2 = ROOT / "regime" / "resultados_v2"
RESULTADOS_JSON = ROOT / "alocacao" / "resultados" / "comparacao_run_backtest.json"

CONFIGS = ["baseline", "structured", "dspy", "combined"]


def rodar() -> dict:
    panel_df = painel.construir_painel()
    previsoes = previsoes_finais.gerar_previsoes(panel_df)
    retorno_futuro = covariancia.retorno_futuro_bruto(panel_df)
    cdi_mensal = panel_df["cdi"].groupby(level="data").first() / 100

    # --- estrategias BL (4 configs x com/sem regime) ---
    results_strategy = {}
    for config in CONFIGS:
        for com_regime in (True, False):
            pesos = backtest.run_backtest(
                previsoes[config], panel_df, com_regime=com_regime, peso_maximo=0.10,
                regime_resultados_dir=REGIME_V2 if com_regime else None,
            )
            chave = f"{config}_{'com_regime' if com_regime else 'sem_regime'}"
            results_strategy[chave] = executar_comparacao._metricas(pesos, retorno_futuro, cdi_mensal)
            m = results_strategy[chave]
            print(f"[estrategia] {chave}: sharpe={m['sharpe_bruto']:+.2f} acum={m['acumulado_bruto']:+.2%} turnover={m['turnover_medio']:.2f}")

    # --- ibovespa ---
    metricas_ibov = executar_comparacao._metricas_ibovespa(panel_df, cdi_mensal)
    print(f"[ibovespa] sharpe={metricas_ibov['sharpe_bruto']:+.2f} acum={metricas_ibov['acumulado_bruto']:+.2%}")

    # --- mean-variance tradicional ---
    results_mv = {}
    for tipo in ("min_risk", "max_ret", "max_sharpe"):
        pesos_mv = backtest_alternativos.run_alternativos_bt(tipo)
        results_mv[tipo] = executar_comparacao._metricas(pesos_mv, retorno_futuro, cdi_mensal)
        m = results_mv[tipo]
        print(f"[mv] {tipo}: sharpe={m['sharpe_bruto']:+.2f} acum={m['acumulado_bruto']:+.2%} turnover={m['turnover_medio']:.2f}")

    # --- equal-weighted ---
    pesos_ew = backtest_alternativos.run_ew_bt()
    metricas_ew = executar_comparacao._metricas(pesos_ew, retorno_futuro, cdi_mensal)
    print(f"[equal_weighted] sharpe={metricas_ew['sharpe_bruto']:+.2f} acum={metricas_ew['acumulado_bruto']:+.2%} turnover={metricas_ew['turnover_medio']:.2f}")

    melhor_chave = max(results_strategy, key=lambda k: results_strategy[k]["sharpe_bruto"])
    print(f"\nMelhor estrategia (maior sharpe bruto): {melhor_chave}")

    resultado_final = {
        "estrategias": results_strategy,
        "ibovespa": metricas_ibov,
        "mean_variance": results_mv,
        "equal_weighted": metricas_ew,
        "melhor_estrategia": melhor_chave,
    }

    RESULTADOS_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTADOS_JSON, "w", encoding="utf-8") as f:
        json.dump(resultado_final, f, ensure_ascii=False, indent=2, default=str)

    print(f"\nSalvo em {RESULTADOS_JSON}")
    return resultado_final


if __name__ == "__main__":
    rodar()
