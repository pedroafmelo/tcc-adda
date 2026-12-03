"""Carteiras da configuração oficial (v7) com retorno anualizado, volatilidade e drawdown sobre o líquido (2026-11-23).

Complementa a tabela de carteiras do backtest (`adda backtest`): para cada estratégia, com e
sem regime, na janela de avaliação e em 2025–26, acrescenta o retorno anualizado como taxa
composta ((1 + acumulado)^(12/meses) − 1, a que bate com o acumulado) e a volatilidade e o
drawdown calculados sobre o retorno líquido de custo (o JSON oficial calcula os dois sobre o
bruto). Gera também as figuras de retorno acumulado e drawdown (líquidos) das carteiras
principais com regime. Os pesos saem do mesmo `adda.backtest.rodar` do oficial; o acumulado
bruto e o líquido de cada estratégia são conferidos contra o documento que ele devolve.

Saída: `tabelas/` (md + tex) e `figuras/` (pdf + png). Uso (da raiz):
uv run python -m analises.carteiras.rodar"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from adda import backtest, configuracao
from alocacao import backtest as bl
from relatorio import figuras, tabelas

AQUI = Path(__file__).resolve().parent
NOMES = {"baseline": "BL Baseline", "structured": "BL Structured", "dspy": "BL DSPy", "combined": "BL Combined"}
NOMES_MV = {"min_risk": "Markowitz mínimo risco", "max_ret": "Markowitz máximo retorno",
            "max_sharpe": "Markowitz máximo Sharpe"}
FIGURA = ["BL Baseline", "BL DSPy", "BL Combined", "BL sem views", "Markowitz máximo Sharpe", "Ibovespa"]


def metricas(bruto: pd.Series, liquido: pd.Series, giro: pd.Series | None) -> dict:
    """Métricas de uma série mensal (já recortada). Vol e drawdown sobre o líquido."""
    meses = len(bruto)
    return {
        "meses": meses,
        "acum_bruto": (1 + bruto).prod() - 1,
        "acum_liquido": (1 + liquido).prod() - 1,
        "anual_bruto": (1 + bruto).prod() ** (12 / meses) - 1,
        "anual_liquido": (1 + liquido).prod() ** (12 / meses) - 1,
        "vol_liquida": liquido.std() * np.sqrt(12),
        "vol_bruta": bruto.std() * np.sqrt(12),
        "dd_liquido": bl.drawdown_maximo(liquido),
        "dd_bruto": bl.drawdown_maximo(bruto),
        "giro": None if giro is None else giro.mean(),
    }


def series_de_pesos(pesos: pd.DataFrame, retorno_futuro: pd.Series, custo: float) -> tuple[pd.Series, pd.Series, pd.Series]:
    """(bruto, líquido, giro) mensais, como em executar_comparacao._metricas."""
    bruto = bl.retorno_carteira(pesos, retorno_futuro)
    giro = bl.turnover_mensal(pesos)
    return bruto, bl.retorno_liquido_de_custo(bruto, giro, custo), giro


def _documento(resultado: dict, grupo: str, chave: str) -> dict:
    if grupo == "bl":
        return resultado["calibradas"]["estrategias"][chave]
    if grupo == "bl_sem_views":
        return resultado["sem_views"]["estrategias"][chave]
    if grupo == "equal_weighted":
        return resultado["calibradas"]["equal_weighted"]
    return resultado["calibradas"]["mean_variance"][chave]


def estrategias(cfg=None) -> dict[tuple[str, str], tuple[pd.Series, pd.Series, pd.Series | None]]:
    """{(nome, regime): (bruto, líquido, giro)} de todas as estratégias do backtest oficial."""
    cfg = cfg or configuracao.carregar()
    ctx = backtest.preparar(cfg)
    resultado = backtest.rodar(cfg, ctx)
    custo = cfg.alocacao.custo_por_perna
    saida = {}
    for grupo, pesos_grupo in resultado["_pesos"].items():
        for chave, pesos in pesos_grupo.items():
            bruto, liquido, giro = series_de_pesos(pesos, ctx.retorno_futuro, custo)
            doc = _documento(resultado, grupo, chave)
            assert abs((1 + bruto).prod() - 1 - doc["acumulado_bruto"]) < 1e-12, (grupo, chave)
            assert abs((1 + liquido).prod() - 1 - doc["acumulado_liquido"]) < 1e-12, (grupo, chave)
            if grupo in ("bl", "bl_sem_views"):
                config, regime = chave.split("_", 1)
                if grupo == "bl_sem_views" and config != "combined":
                    continue  # sem views a carteira não depende da configuração
                nome = NOMES[config] if grupo == "bl" else "BL sem views"
                saida[(nome, "com" if regime == "com_regime" else "sem")] = (bruto, liquido, giro)
            else:
                saida[(NOMES_MV.get(chave, "Pesos iguais"), "—")] = (bruto, liquido, giro)
    ibov = pd.Series(resultado["calibradas"]["ibovespa"]["retorno_mensal"], dtype=float).rename(index=pd.Timestamp)
    saida[("Ibovespa", "—")] = (ibov, ibov, None)
    return saida


def vol(v: float) -> str:
    return tabelas.num(100 * v, 1, sinal=False) + "%"


def _linha(nome: str, regime: str, m: dict) -> list[str]:
    return [nome, regime, tabelas.pct(m["acum_bruto"]), tabelas.pct(m["acum_liquido"]), tabelas.pct(m["anual_bruto"]),
            tabelas.pct(m["anual_liquido"]), vol(m["vol_liquida"]), tabelas.pct(m["dd_liquido"]),
            tabelas.pct(m["dd_bruto"]), "—" if m["giro"] is None else tabelas.num(m["giro"], sinal=False)]


CABECALHO = ["Estratégia", "Regime", "Acum. bruto", "Acum. líq.", "Anual. bruto", "Anual. líq.", "Vol. anual. (líq.)",
             "Máx. DD (líq.)", "Máx. DD (bruto)", "Giro"]


def _no_mes_realizado(serie: pd.Series) -> pd.Series:
    """Índice = fim do mês em que o retorno aconteceu (formação + 1 mês), com o ponto 0 no início."""
    realizado = serie.set_axis(serie.index + pd.offsets.MonthEnd(2))
    inicio = realizado.index[0] - pd.offsets.MonthEnd(1)
    return pd.concat([pd.Series([0.0], index=[inicio]), realizado])


def rodar() -> dict:
    series = estrategias()
    cfg = configuracao.carregar()
    inicio_holdout = cfg.treino["inicio_holdout"]
    resumo = {}
    for janela, recorte in (("janela_toda", None), ("2025_26", inicio_holdout)):
        linhas = []
        for (nome, regime), (bruto, liquido, giro) in series.items():
            if recorte:
                bruto, liquido, giro = (s.loc[recorte:] if s is not None else None for s in (bruto, liquido, giro))
            m = metricas(bruto, liquido, giro)
            resumo[(janela, nome, regime)] = m
            linhas.append(_linha(nome, regime, m))
        tabelas.escrever(f"carteiras_{janela}", CABECALHO, linhas, AQUI / "tabelas")

    principais = {nome: _no_mes_realizado(series[(nome, "com" if nome.startswith("BL") else "—")][1]) for nome in FIGURA}
    figuras.retorno_acumulado(principais, AQUI / "figuras" / "retorno_acumulado_liquido")
    figuras.drawdown(principais, AQUI / "figuras" / "drawdown_liquido")
    return resumo


if __name__ == "__main__":
    resumo = rodar()
    for (janela, nome, regime), m in resumo.items():
        print(f"{janela:12s} {nome:26s} {regime:3s} anual líq {m['anual_liquido']:+.2%} vol líq {m['vol_liquida']:.2%} "
              f"dd líq {m['dd_liquido']:+.2%} (bruto {m['dd_bruto']:+.2%})")
