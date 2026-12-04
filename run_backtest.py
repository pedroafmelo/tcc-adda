"""Execucao da pipeline do backtest -- monta a tabela comparativa final:
estrategias BL (4 configs x com/sem regime) x mean-variance tradicional
(min_risk/max_ret/max_sharpe, alocacao/backtest_alternativos.py) x
equal-weighted x Ibovespa. Salva tudo em JSON pra montar o relatorio."""

import json
from pathlib import Path

from adda import configuracao
from alocacao import backtest, backtest_alternativos, covariancia, executar_comparacao, previsoes_finais
from mega_brain import painel, runner
from modelagem import avaliacao
from relatorio.tempos import cronometro

ROOT = Path(__file__).resolve().parent
REGIME_V2 = ROOT / "regime" / "resultados_v2"
RESULTADOS_JSON = ROOT / "alocacao" / "resultados" / "comparacao_run_backtest.json"

CONFIGS = ["baseline", "structured", "dspy", "combined"]
# Subperíodo não usado por nenhuma escolha de features/modelo/g/teto. ATENÇÃO: foi
# visto na v1 antes da calibração das views e das correções do Black-Litterman
# (ver alocacao/resultados/versoes/) -- declarar no TCC; não é "intocado".
INICIO_HOLDOUT = "2025-01-01"


def rodar(views: str = "calibradas", modelos: str = "vencedor", saida: Path = RESULTADOS_JSON) -> dict:
    """`views`: "calibradas" (oficial: Grinold & Kahn, IC de validação <= 2021),
    "cruas" (previsão do modelo direto como view -- só para comparação) ou
    "nenhuma" (Black-Litterman sem views = referência sem informação do modelo).
    `modelos`: "vencedor" (regra de seleção) ou "arvore" (melhor árvore -- robustez)."""
    panel_df = painel.construir_painel()
    params = configuracao.carregar().alocacao  # oficial (v7): volatilidade residual nas views
    configuracao_final = json.loads(previsoes_finais.CONFIGURACAO_FINAL.read_text(encoding="utf-8"))
    if views == "cruas" and configuracao_final.get("protocolo"):
        raise ValueError("views cruas exigem previsão em unidade de retorno; com o protocolo v6 ela está em z")
    escolha = configuracao_final["modelos"]
    if modelos == "arvore":
        escolha = {nome: m["melhor_arvore"] for nome, m in escolha.items()}
    # "nenhuma": IC 0 -> views_calibradas não gera view (BL = prior de equilíbrio)
    ics = {nome: {"calibradas": m["ic_validacao"], "cruas": None, "nenhuma": 0.0}[views] for nome, m in escolha.items()}
    if views == "nenhuma":  # IC 0 -> nenhuma view: as previsões nem são lidas, não treina os modelos à toa
        previsoes = {config: None for config in escolha}
    else:
        previsoes = previsoes_finais.gerar_previsoes(panel_df, usar_arvore=(modelos == "arvore"))
    alvo = runner.calcular_alvo(panel_df)
    qualidade_previsoes = {}
    for config, prev in previsoes.items():
        if prev is None:
            continue
        datas_prev = prev.index.get_level_values("data")
        qualidade_previsoes[config] = {}
        for janela, recorte in (("janela_toda", prev), ("holdout_2025_2026", prev[datas_prev >= INICIO_HOLDOUT])):
            r = avaliacao.avaliar_previsoes(recorte, alvo)
            qualidade_previsoes[config][janela] = {"ic_medio": float(r.ic_medio), "ic_std": float(r.ic_std), "sharpe_ls": float(r.sharpe)}
        print(f"[previsoes] {config}: {qualidade_previsoes[config]}")
    retorno_futuro = covariancia.retorno_futuro_bruto(panel_df)
    cdi_mensal = panel_df["cdi"].groupby(level="data").first() / 100

    # --- estrategias BL (4 configs x com/sem regime) ---
    results_strategy, holdout_strategy = {}, {}
    for config in CONFIGS:
        for com_regime in (True, False):
            with cronometro("backtest_bl", config=config, com_regime=com_regime, views=views):
                pesos = backtest.run_backtest(
                    previsoes[config], panel_df, com_regime=com_regime, peso_maximo=0.10,
                    regime_resultados_dir=REGIME_V2 if com_regime else None, ic=ics[config], params=params,
                )
            chave = f"{config}_{'com_regime' if com_regime else 'sem_regime'}"
            results_strategy[chave] = executar_comparacao._metricas(pesos, retorno_futuro, cdi_mensal)
            holdout_strategy[chave] = executar_comparacao._metricas(pesos, retorno_futuro, cdi_mensal, INICIO_HOLDOUT)
            m = results_strategy[chave]
            print(f"[estrategia] {chave}: sharpe={m['sharpe_bruto']:+.2f} acum={m['acumulado_bruto']:+.2%} turnover={m['turnover_medio']:.2f}")

    # --- ibovespa ---
    metricas_ibov = executar_comparacao._metricas_ibovespa(panel_df, cdi_mensal)
    holdout_ibov = executar_comparacao._metricas_ibovespa(panel_df, cdi_mensal, INICIO_HOLDOUT)
    print(f"[ibovespa] sharpe={metricas_ibov['sharpe_bruto']:+.2f} acum={metricas_ibov['acumulado_bruto']:+.2%}")

    # --- mean-variance tradicional ---
    results_mv, holdout_mv = {}, {}
    for tipo in ("min_risk", "max_ret", "max_sharpe"):
        pesos_mv = backtest_alternativos.run_alternativos_bt(tipo)
        results_mv[tipo] = executar_comparacao._metricas(pesos_mv, retorno_futuro, cdi_mensal)
        holdout_mv[tipo] = executar_comparacao._metricas(pesos_mv, retorno_futuro, cdi_mensal, INICIO_HOLDOUT)
        m = results_mv[tipo]
        print(f"[mv] {tipo}: sharpe={m['sharpe_bruto']:+.2f} acum={m['acumulado_bruto']:+.2%} turnover={m['turnover_medio']:.2f}")

    # --- equal-weighted ---
    pesos_ew = backtest_alternativos.run_ew_bt()
    metricas_ew = executar_comparacao._metricas(pesos_ew, retorno_futuro, cdi_mensal)
    holdout_ew = executar_comparacao._metricas(pesos_ew, retorno_futuro, cdi_mensal, INICIO_HOLDOUT)
    print(f"[equal_weighted] sharpe={metricas_ew['sharpe_bruto']:+.2f} acum={metricas_ew['acumulado_bruto']:+.2%} turnover={metricas_ew['turnover_medio']:.2f}")

    melhor_chave = max(results_strategy, key=lambda k: results_strategy[k]["sharpe_bruto"])
    print(f"\nMelhor estrategia (maior sharpe bruto): {melhor_chave}")

    resultado_final = {
        "estrategias": results_strategy,
        "ibovespa": metricas_ibov,
        "mean_variance": results_mv,
        "equal_weighted": metricas_ew,
        "versao": {"views": views, "modelos": modelos, "ic_validacao": ics,
                   "modelo_por_config": {n: m["modelo"] for n, m in escolha.items()}},
        "melhor_estrategia": melhor_chave,
        "qualidade_previsoes": qualidade_previsoes,
        "holdout_2025_2026": {
            "inicio": INICIO_HOLDOUT,
            "estrategias": holdout_strategy,
            "ibovespa": holdout_ibov,
            "mean_variance": holdout_mv,
            "equal_weighted": holdout_ew,
        },
    }

    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump(resultado_final, f, ensure_ascii=False, indent=2, default=str)

    print(f"\nSalvo em {saida}")
    return resultado_final


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Backtest final da esteira ADFS.")
    parser.add_argument("--views", choices=["calibradas", "cruas", "nenhuma"], default="calibradas")
    parser.add_argument("--modelos", choices=["vencedor", "arvore"], default="vencedor")
    parser.add_argument("--saida", type=Path, default=RESULTADOS_JSON)
    args = parser.parse_args()
    rodar(args.views, args.modelos, args.saida)
