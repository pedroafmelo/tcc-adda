"""Tabela principal das carteiras da configuração oficial (v7) para a Avaliação (2026-11-26).

Janela de avaliação (carteiras formadas de jan/2022 a mai/2026, 53 meses), tudo sobre o retorno
líquido de custo: acumulado, anualizado (taxa composta, (1 + acum)^(12/meses) − 1), volatilidade
anualizada, Sharpe em excesso ao CDI (`alocacao.backtest.sharpe_carteira`, a função oficial),
máximo drawdown e giro médio (½Σ|Δw| sobre os pesos-alvo). O Ibovespa não paga custo nem tem giro.
Informa também o CDI acumulado e anualizado nos mesmos meses de retorno (o CDI de t+1 para a
carteira formada em t, o mesmo alinhamento do Sharpe).

Séries de `analises.carteiras.rodar.estrategias` (pesos do backtest oficial, acumulados conferidos).
Conferências: Sharpe líquido de cada estratégia = o do JSON oficial da v7; BL Structured = BL sem
views mês a mês (IC de validação da Structured <= 0). Saída: tabelas/carteiras_principal.{md,tex}.
Uso (da raiz): uv run python -m analises.carteiras.tabela_principal"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from adda import backtest, configuracao
from alocacao import backtest as bl
from analises.carteiras.rodar import AQUI, estrategias, metricas, vol
from mega_brain import painel
from relatorio import tabelas

OFICIAL = AQUI.parent.parent / "alocacao" / "resultados" / "versoes" / "v7_rede_calibrada" / "comparacao_run_backtest.json"
ORDEM = [("BL Baseline", "com"), ("BL Baseline", "sem"), ("BL sem views", "com"), ("BL sem views", "sem"),
         ("BL DSPy", "com"), ("BL DSPy", "sem"), ("BL Combined", "com"), ("BL Combined", "sem"),
         ("Markowitz mínimo risco", "—"), ("Markowitz máximo retorno", "—"), ("Markowitz máximo Sharpe", "—"),
         ("Pesos iguais", "—"), ("Ibovespa", "—")]
ROTULO = {"BL sem views": "BL Structured (= sem views)"}
CHAVE_OFICIAL = {"BL Baseline": "baseline", "BL sem views": "structured", "BL DSPy": "dspy", "BL Combined": "combined"}
CHAVE_MV = {"Markowitz mínimo risco": "min_risk", "Markowitz máximo retorno": "max_ret", "Markowitz máximo Sharpe": "max_sharpe"}
CABECALHO = ["Estratégia", "Regime", "Acum. líq.", "Anual. líq.", "Vol. anual. líq.", "Sharpe líq.", "Máx. DD líq.", "Giro"]


def _sharpe_oficial(doc: dict, nome: str, regime: str) -> float:
    if nome in CHAVE_OFICIAL:
        return doc["estrategias"][f"{CHAVE_OFICIAL[nome]}_{regime}_regime"]["sharpe_liquido"]
    if nome in CHAVE_MV:
        return doc["mean_variance"][CHAVE_MV[nome]]["sharpe_liquido"]
    if nome == "Pesos iguais":
        return doc["equal_weighted"]["sharpe_liquido"]
    return doc["ibovespa"]["sharpe_bruto"]  # sem custo: líquido = bruto


def rodar() -> dict:
    cfg = configuracao.carregar()
    series = estrategias(cfg)
    cdi_mensal = backtest.preparar(cfg).cdi_mensal
    doc = json.loads(OFICIAL.read_text(encoding="utf-8"))

    # Structured sem views = BL sem views (mesma carteira, mês a mês)
    for regime in ("com", "sem"):
        a, b = series[("BL Structured", regime)][1], series[("BL sem views", regime)][1]
        assert (a - b).abs().max() < 1e-12, f"Structured {regime} regime deveria ser igual ao BL sem views"

    datas = series[("BL Combined", "com")][1].index
    # o retorno do Ibovespa gravado no JSON é arredondado; aqui vai a série cheia (a do Sharpe oficial)
    ibov = painel.carregar_ibovespa().reindex(datas)
    assert (ibov - series[("Ibovespa", "—")][1]).abs().max() < 1e-6
    series[("Ibovespa", "—")] = (ibov, ibov, None)
    cdi = cdi_mensal.shift(-1).reindex(datas)  # CDI do mês do retorno (t -> t+1)
    assert cdi.notna().all() and len(datas) == 53, "CDI incompleto ou janela fora dos 53 meses"
    cdi_acum = (1 + cdi).prod() - 1
    cdi_anual = (1 + cdi_acum) ** (12 / len(cdi)) - 1

    linhas, resumo = [], {}
    for nome, regime in ORDEM:
        bruto, liquido, giro = series[(nome, regime)]
        assert liquido.index.equals(datas), nome
        m = metricas(bruto, liquido, giro)
        m["sharpe_liquido"] = bl.sharpe_carteira(liquido, cdi_mensal)
        assert abs(m["sharpe_liquido"] - _sharpe_oficial(doc, nome, regime)) < 1e-12, (nome, regime)
        resumo[(nome, regime)] = m
        linhas.append([ROTULO.get(nome, nome), regime, tabelas.pct(m["acum_liquido"]), tabelas.pct(m["anual_liquido"]),
                       vol(m["vol_liquida"]), tabelas.num(m["sharpe_liquido"]), tabelas.pct(m["dd_liquido"]),
                       "—" if m["giro"] is None else tabelas.num(m["giro"], sinal=False)])
    linhas.append(["CDI", "—", tabelas.pct(cdi_acum), tabelas.pct(cdi_anual), "—", "—", "—", "—"])
    tabelas.escrever("carteiras_principal", CABECALHO, linhas, AQUI / "tabelas")
    resumo["cdi"] = {"acumulado": cdi_acum, "anualizado": cdi_anual, "meses": len(cdi),
                     "de": f"{datas[0] + pd.DateOffset(months=1):%Y-%m}", "ate": f"{datas[-1] + pd.DateOffset(months=1):%Y-%m}"}
    return resumo


if __name__ == "__main__":
    resumo = rodar()
    print((AQUI / "tabelas" / "carteiras_principal.md").read_text())
    print("CDI:", {k: (round(v, 6) if isinstance(v, float) else v) for k, v in resumo["cdi"].items()})
    print("anual. líq. Combined com (conferência):", np.round(resumo[("BL Combined", "com")]["anual_liquido"], 6))
