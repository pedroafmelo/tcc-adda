"""Sensibilidade do Black-Litterman a g, teto por ativo e custo (2026-11-23).

BL com regime, janela de avaliação, variando um parâmetro de cada vez com os demais no
oficial (g = 2, teto = 10%, custo = 20 bps por perna), para Baseline, DSPy, Combined e BL
sem views (a Structured não entra: IC de validação <= 0, é igual ao BL sem views). Usa a
mesma chamada do BL da simulação do dashboard (`adda.dashboard.dados.simular`:
`alocacao.backtest.run_backtest` com `ParametrosAlocacao` trocados). O custo não muda os
pesos, só o líquido. Volatilidade e drawdown sobre o líquido (ver analises/carteiras).

Volatilidade nas views (2026-12-03): residual (contra o Ibovespa, como em Grinold e Kahn; oficial
desde a v7) contra total (raiz da diagonal de Σ, a da v6) -- `ParametrosAlocacao.volatilidade_views`.

Decomposição do regime (2026-11-26): o g ligado só no Ω, só no δ, nos dois (oficial) e em
nenhum (sem regime), com g = 2 (`ParametrosAlocacao.regime_no_omega` / `regime_no_delta`).

Conferências: a linha oficial bate com o backtest oficial (com e sem regime), g = 1 é igual ao
BL sem regime e, no BL sem views, g só no Ω = sem regime e g só no δ = com regime.
Saída: `tabelas/` (md + tex). Uso (da raiz): uv run python -m analises.sensibilidade.rodar"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pandas as pd

from adda import backtest, configuracao
from alocacao import backtest as bl
from analises.carteiras.rodar import metricas, series_de_pesos, vol
from relatorio import tabelas

AQUI = Path(__file__).resolve().parent
CONFIGS = {"baseline": "BL Baseline", "dspy": "BL DSPy", "combined": "BL Combined", None: "BL sem views"}
GRADES = {
    "g_regime": ("Fator de regime g", [1.0, 1.5, 2.0, 3.0, 4.0], lambda v: tabelas.num(v, 1, sinal=False)),
    "teto_por_ativo": ("Teto por ativo", [0.05, 0.10, 0.15, 0.20], lambda v: f"{v:.0%}"),
    "custo_por_perna": ("Custo por perna", [0.0, 0.0020, 0.0050, 0.0100], lambda v: f"{v * 1e4:.0f} bps"),
    "volatilidade_views": ("Volatilidade nas views", ["total", "residual"], str),
}
CABECALHO = ["Carteira", "{}", "Acum. líq.", "Vol. anual. (líq.)", "Máx. DD (líq.)", "Giro"]


def rodar() -> dict:
    cfg = configuracao.carregar()
    ctx = backtest.preparar(cfg)
    oficial = cfg.alocacao
    comum = dict(panel_df=ctx.panel, regime_fn=backtest._regime_fn(ctx), datas=ctx.datas)

    def pesos(config, params, com_regime=True):
        if config is None:
            return bl.run_backtest(None, ic=0.0, com_regime=com_regime, params=params, **comum)
        ic = ctx.art.configuracao["modelos"][config]["ic_validacao"]
        return bl.run_backtest(ctx.previsoes[config], ic=ic, com_regime=com_regime, params=params, **comum)

    pesos_oficiais = {config: pesos(config, oficial) for config in CONFIGS}
    resumo = {}
    for campo, (rotulo, valores, fmt) in GRADES.items():
        linhas = []
        for config, nome in CONFIGS.items():
            for valor in valores:
                params = replace(oficial, **{campo: valor})
                w = pesos_oficiais[config] if campo == "custo_por_perna" or valor == getattr(oficial, campo) else pesos(config, params)
                bruto, liquido, giro = series_de_pesos(w, ctx.retorno_futuro, params.custo_por_perna)
                m = metricas(bruto, liquido, giro)
                resumo[(campo, nome, valor)] = m
                marca = " (oficial)" if valor == getattr(oficial, campo) else ""
                linhas.append([nome, fmt(valor) + marca, tabelas.pct(m["acum_liquido"]), vol(m["vol_liquida"]),
                               tabelas.pct(m["dd_liquido"]), tabelas.num(m["giro"], sinal=False)])
        cabecalho = [c.format(rotulo) for c in CABECALHO]
        tabelas.escrever(f"sensibilidade_{campo}", cabecalho, linhas, AQUI / "tabelas")

    # decomposição do regime: o g atua no Ω (confiança nas views) e no δ (aversão ao risco do otimizador)
    sem_regime = {config: pesos(config, oficial, com_regime=False) for config in CONFIGS}
    linhas = []
    for config, nome in CONFIGS.items():
        variantes = {
            "nenhum (sem regime)": sem_regime[config],
            "só no Ω": pesos(config, replace(oficial, regime_no_delta=False)),
            "só no δ": pesos(config, replace(oficial, regime_no_omega=False)),
            "Ω e δ (com regime, oficial)": pesos_oficiais[config],
        }
        if config is None:  # sem views o Ω não entra: só Ω = sem regime e só δ = com regime
            assert (variantes["só no Ω"] - sem_regime[config]).abs().max().max() < 1e-12
            assert (variantes["só no δ"] - pesos_oficiais[config]).abs().max().max() < 1e-12
        for rotulo, w in variantes.items():
            m = metricas(*series_de_pesos(w, ctx.retorno_futuro, oficial.custo_por_perna))
            resumo[("decomposicao_regime", nome, rotulo)] = m
            linhas.append([nome, rotulo, tabelas.pct(m["acum_liquido"]), vol(m["vol_liquida"]),
                           tabelas.pct(m["dd_liquido"]), tabelas.num(m["giro"], sinal=False)])
    tabelas.escrever("sensibilidade_decomposicao_regime", [c.format("g atua em") for c in CABECALHO], linhas,
                     AQUI / "tabelas")

    # conferências
    referencia = backtest.rodar(cfg, ctx)
    for config, nome in CONFIGS.items():
        doc = (referencia["sem_views"]["estrategias"]["combined_com_regime"] if config is None
               else referencia["calibradas"]["estrategias"][f"{config}_com_regime"])
        assert abs(resumo[("g_regime", nome, oficial.g_regime)]["acum_liquido"] - doc["acumulado_liquido"]) < 1e-12, nome
        doc_sem = (referencia["sem_views"]["estrategias"]["combined_sem_regime"] if config is None
                   else referencia["calibradas"]["estrategias"][f"{config}_sem_regime"])
        assert abs(resumo[("decomposicao_regime", nome, "nenhum (sem regime)")]["acum_liquido"]
                   - doc_sem["acumulado_liquido"]) < 1e-12, nome
        g1 = pesos(config, replace(oficial, g_regime=1.0))
        assert (sem_regime[config] - g1).abs().max().max() < 1e-12, f"{nome}: g = 1 deveria ser igual a sem regime"
    # sem views não há σ de view: a volatilidade residual não pode mudar o BL sem views
    assert resumo[("volatilidade_views", CONFIGS[None], "residual")] == resumo[("volatilidade_views", CONFIGS[None], "total")]
    return resumo


if __name__ == "__main__":
    resumo = rodar()
    for (campo, nome, valor), m in resumo.items():
        print(f"{campo:16s} {valor:<6} {nome:14s} acum líq {m['acum_liquido']:+.2%} vol {m['vol_liquida']:.2%} "
              f"dd {m['dd_liquido']:+.2%} giro {m['giro']:.2f}")
