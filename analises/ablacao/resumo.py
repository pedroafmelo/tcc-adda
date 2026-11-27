"""Resumo das ablações para a seção de avaliação: tabela (markdown + JSON) e
figura da distribuição das métricas nas sementes, com a linha do original (versão final).

p-valor empírico = (k + 1) / (n + 1), k = sementes com métrica >= original:
a chance de uma versão com a atenção embaralhada ir tão bem quanto a original."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, MaxNLocator

from adda import configuracao
from alocacao import backtest
from analises.ablacao import trends
from analises.carteiras.rodar import estrategias
from relatorio import estilo_tcc

VERSOES = trends.RAIZ / "alocacao" / "resultados" / "versoes"
# métricas em que "maior é melhor" (drawdown é negativo: maior = queda menor); acumulado, Sharpe e
# drawdown sobre o retorno líquido de custo
METRICAS = {
    "ic_medio": "IC médio",
    "ic_holdout": "IC holdout 2025–26",
    "acumulado_bruto": "Acum. bruto",
    "acumulado_liquido": "Acum. líquido",
    "sharpe_liquido": "Sharpe líquido",
    "max_drawdown_liquido": "Máx. drawdown líquido",
}
VARIANTES = {"por_ativo": "Atenção por ativo embaralhada", "macro": "Atenção macro embaralhada"}


def p_valor_empirico(valores: list[float], original: float) -> float:
    valores = np.asarray(valores)
    return float(((valores >= original).sum() + 1) / (len(valores) + 1))


def _ler(variante: str) -> list[dict]:
    caminho = trends.RESULTADOS / f"trends_{variante}.jsonl"
    return [json.loads(l) for l in caminho.read_text().splitlines() if l.strip()]


def rodar() -> dict:
    regime = json.loads((trends.RESULTADOS / "regime_sem_crise.json").read_text(encoding="utf-8"))
    original = regime["carteira"]["regime_original"]
    referencia = json.loads((VERSOES / f"{trends.VERSAO}_sem_views_referencia" / "comparacao_run_backtest.json").read_text())
    ref = referencia["estrategias"]["combined_com_regime"]
    # o JSON da referência só guarda o retorno bruto: o líquido vem das séries da tabela principal das carteiras
    series = estrategias(configuracao.carregar())
    sem_views, combined = series[("BL sem views", "com")][1], series[("BL Combined", "com")][1]
    assert abs((1 + sem_views).prod() - 1 - ref["acumulado_liquido"]) < 1e-9, "BL sem views difere da referência"
    assert abs(backtest.drawdown_maximo(combined) - original["max_drawdown_liquido"]) < 1e-12, "original difere da Combined com regime"
    ref = {**ref, "max_drawdown_liquido": float(backtest.drawdown_maximo(sem_views))}

    resumo = {"original": original, "variantes": {}, "regime": regime["carteira"], "meses_que_mudaram": regime["meses_que_mudaram"]}
    for variante in VARIANTES:
        linhas = _ler(variante)
        resumo["variantes"][variante] = {
            "n_sementes": len(linhas),
            **{
                m: {
                    "media": float(np.mean([l[m] for l in linhas])),
                    "desvio": float(np.std([l[m] for l in linhas], ddof=1)),
                    "p_valor": p_valor_empirico([l[m] for l in linhas], original[m]),
                }
                for m in METRICAS
            },
        }
    (trends.RESULTADOS / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    _tabela(resumo, ref)
    _figura()
    return resumo


def _pct(x):
    return estilo_tcc.numero(100 * x, 1) + "%"


def _tabela(resumo: dict, ref: dict) -> None:
    o = resumo["original"]
    cab = "| Versão | " + " | ".join(METRICAS.values()) + " |"
    linhas = [
        f"# Ablações da configuração final ({trends.VERSAO}, Combined, com regime)", "",
        "Janela jan/2022–mai/2026. Permutações: média ± desvio nas sementes e p-valor empírico",
        "((k + 1)/(n + 1), k = sementes com métrica ≥ original). Custo: 20 bps por perna.", "",
        cab, "|" + "---|" * (len(METRICAS) + 1),
        f"| **Original ({trends.VERSAO})** | " + " | ".join(
            estilo_tcc.numero(o[m], 4) if m.startswith("ic") else (estilo_tcc.numero(o[m], 2) if m.startswith("sharpe") else _pct(o[m]))
            for m in METRICAS) + " |",
    ]
    for variante, nome in VARIANTES.items():
        v = resumo["variantes"][variante]
        celulas = []
        for m in METRICAS:
            fmt = (lambda x: estilo_tcc.numero(x, 4)) if m.startswith("ic") else ((lambda x: estilo_tcc.numero(x, 2)) if m.startswith("sharpe") else _pct)
            celulas.append(f"{fmt(v[m]['media'])} ± {fmt(v[m]['desvio']).lstrip('+')} (p = {estilo_tcc.numero(v[m]['p_valor'], 2)})")
        linhas.append(f"| {nome} ({v['n_sementes']} sementes) | " + " | ".join(celulas) + " |")
    for chave, nome in (("regime_sem_crise", "Regime sem atenção a \"crise\""), ("sem_regime", "Sem regime")):
        r = resumo["regime"][chave]
        linhas.append(f"| {nome} | " + " | ".join(
            estilo_tcc.numero(r[m], 4) if m.startswith("ic") else (estilo_tcc.numero(r[m], 2) if m.startswith("sharpe") else _pct(r[m]))
            for m in METRICAS) + " |")
    linhas.append("| BL sem views (referência) | — | — | " + " | ".join(
        [_pct(ref["acumulado_bruto"]), _pct(ref["acumulado_liquido"]), estilo_tcc.numero(ref["sharpe_liquido"], 2), _pct(ref["max_drawdown_liquido"])]) + " |")
    linhas += ["", f"Meses em que o regime sem atenção a \"crise\" difere do original: {len(resumo['meses_que_mudaram'])}.", ""]
    (trends.RESULTADOS / "ablacoes.md").write_text("\n".join(linhas), encoding="utf-8")


def _figura() -> None:
    """Distribuição de 4 métricas nas sementes, por variante, com a linha do original."""
    estilo_tcc.aplicar_estilo()
    original = json.loads((trends.RESULTADOS / "resumo.json").read_text())["original"]
    escolhidas = ["ic_medio", "acumulado_liquido", "sharpe_liquido", "max_drawdown_liquido"]
    fig, eixos = plt.subplots(2, 2, figsize=(estilo_tcc.LARGURA_TEXTO, 4.6))
    for eixo, m in zip(eixos.flat, escolhidas):
        for cor, (variante, nome) in zip(estilo_tcc.SERIES, VARIANTES.items()):
            valores = [l[m] for l in _ler(variante)]
            eixo.hist(valores, bins=20, color=cor, alpha=0.55, label=nome)
        eixo.axvline(original[m], color=estilo_tcc.TEXTO, lw=1.4, ls="--", label=f"Original ({trends.VERSAO})")
        eixo.set_title(METRICAS[m], loc="left")
        eixo.set_ylabel("Sementes")
        eixo.yaxis.set_major_locator(MaxNLocator(integer=True))  # contagem de sementes
        if m in ("acumulado_liquido", "max_drawdown_liquido"):
            eixo.xaxis.set_major_formatter(FuncFormatter(lambda x, _: estilo_tcc.numero(100 * x, 0) + "%"))
    linhas, rotulos = eixos[0, 0].get_legend_handles_labels()
    fig.legend(linhas, rotulos, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    estilo_tcc.salvar(fig, trends.RESULTADOS / "ablacao_permutacao")
    plt.close(fig)


if __name__ == "__main__":
    rodar()
    print((trends.RESULTADOS / "ablacoes.md").read_text())
