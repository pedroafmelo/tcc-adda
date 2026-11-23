"""Relatório mensal de alocação em PDF (gerado pelo `adda allocate`).

Página 1: regime, carteira contra o benchmark (Ibovespa renormalizado entre os
ativos investíveis). Página 2: mudanças contra o mês anterior, exposição setorial
e avisos (δ de contingência, ativos excluídos por liquidez ou histórico etc.)."""

from __future__ import annotations

import textwrap
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
import pandas as pd  # noqa: E402

A4 = (8.27, 11.69)
AZUL, LARANJA, CINZA, TEXTO = "#2a78d6", "#eb6834", "#9a9893", "#0b0b0b"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
REGIME = {None: "não usado", 0: "calmo", 1: "estresse"}


def _mes(data: pd.Timestamp) -> str:
    return f"{MESES[data.month - 1]}/{data.year}"


def _pct(valor: float, casas: int = 1, sinal: bool = False) -> str:
    return f"{100 * valor:{'+' if sinal else ''}.{casas}f}%".replace(".", ",")


def _num(valor: float, casas: int = 2, sinal: bool = False) -> str:
    return f"{valor:{'+' if sinal else ''}.{casas}f}".replace(".", ",")


def _cabecalho(fig, a, pagina: int) -> None:
    r = a.atual
    fig.text(0.07, 0.955, "ADDA — Relatório mensal de alocação", fontsize=16, weight="bold", color=TEXTO)
    proximo = a.mes + pd.DateOffset(months=1)
    linha = (f"Decisão: {_mes(a.mes)} (dados até o fim do mês)  ·  Carteira para {_mes(proximo)}  ·  "
             f"Configuração: {a.configuracao}  ·  Regime: {REGIME[r.regime]} (fator {_num(r.fator, 1)})")
    fig.text(0.07, 0.935, linha, fontsize=8.5, color="#52514e")
    fig.text(0.93, 0.02, f"Gerado em {date.today():%d/%m/%Y}  ·  página {pagina}/2", fontsize=7, color=CINZA, ha="right")


def _pagina_carteira(pdf, a) -> None:
    from data_extraction import config as data_config

    r = a.atual
    setor = {t.ticker: t.termo_setorial for t in data_config.carregar_universo()}
    fig = plt.figure(figsize=A4)
    _cabecalho(fig, a, 1)

    pesos = r.pesos[r.pesos > 1e-6].sort_values(ascending=False)
    bench = r.pesos_mercado.reindex(pesos.index).fillna(0.0)
    resumo = (f"{len(pesos)} ativos na carteira de {len(r.pesos)} investíveis  ·  δ = {_num(r.delta)}"
              f"{' (contingência)' if r.contingencia else ''}  ·  views: {len(r.views)}  ·  IC de validação: {_num(r.ic, 4, True)}")
    fig.text(0.07, 0.905, resumo, fontsize=8.5, color=TEXTO)

    ax = fig.add_axes([0.07, 0.62, 0.86, 0.26])
    top = pesos.index[:15]
    x = range(len(top))
    ax.bar([i - 0.2 for i in x], pesos[top], width=0.4, color=AZUL, label="Carteira")
    ax.bar([i + 0.2 for i in x], bench[top], width=0.4, color=CINZA, label="Benchmark (Ibovespa)")
    ax.set_xticks(list(x), top, rotation=45, ha="right", fontsize=7.5)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _pct(v, 0)))
    ax.set_title("Maiores pesos: carteira x benchmark", fontsize=10, loc="left")
    ax.legend(fontsize=7.5, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)

    mostrados = pesos.index[:26]
    linhas = [[t, textwrap.shorten(setor.get(t, "—"), 40), _pct(pesos[t], 2), _pct(bench[t], 2), _pct(pesos[t] - bench[t], 2, True)]
              for t in mostrados]
    if len(pesos) > len(mostrados):
        resto = pesos.index[len(mostrados):]
        linhas.append([f"+{len(resto)} ativos", "", _pct(pesos[resto].sum(), 2), _pct(bench[resto].sum(), 2),
                       _pct(pesos[resto].sum() - bench[resto].sum(), 2, True)])
    tabela_ax = fig.add_axes([0.07, 0.07, 0.86, 0.48])
    tabela_ax.axis("off")
    tabela_ax.set_title("Carteira do mês", fontsize=10, loc="left")
    tabela = tabela_ax.table(cellText=linhas, colLabels=["Ativo", "Setor", "Carteira", "Benchmark", "Diferença"],
                             loc="upper left", cellLoc="left", colLoc="left", colWidths=[0.14, 0.41, 0.15, 0.15, 0.15])
    tabela.auto_set_font_size(False)
    tabela.set_fontsize(7.5)
    tabela.scale(1, 1.25)
    for (linha, _), celula in tabela.get_celld().items():
        celula.set_edgecolor("#e4e3df")
        if linha == 0:
            celula.set_text_props(weight="bold")
    pdf.savefig(fig)
    plt.close(fig)


def _lista(fig, y: float, titulo: str, itens: list[str], largura: int = 110) -> float:
    fig.text(0.07, y, titulo, fontsize=10, weight="bold", color=TEXTO)
    y -= 0.022
    for item in itens or ["—"]:
        for i, trecho in enumerate(textwrap.wrap(item, largura)):
            fig.text(0.09, y, ("• " if i == 0 else "  ") + trecho, fontsize=8, color=TEXTO)
            y -= 0.016
    return y - 0.01


def _pagina_mudancas(pdf, a) -> None:
    fig = plt.figure(figsize=A4)
    _cabecalho(fig, a, 2)
    m = a.mudancas
    y = 0.9
    if m["giro"] is None:
        y = _lista(fig, y, "Mudanças contra o mês anterior", ["sem mês anterior com modelo (primeiro mês da avaliação)"])
    else:
        anterior = _mes(a.mes - pd.DateOffset(months=1))
        itens = [
            f"Giro (uma perna): {_pct(m['giro'])} da carteira",
            f"Entradas ({len(m['entradas'])}): {', '.join(m['entradas']) or '—'}",
            f"Saídas ({len(m['saidas'])}): {', '.join(m['saidas']) or '—'}",
            "Maiores aumentos: " + (", ".join(f"{t} {_pct(v, 1, True)}" for t, v in list(m["aumentos"].items())[:8]) or "—"),
            "Maiores reduções: " + (", ".join(f"{t} {_pct(v, 1, True)}" for t, v in list(m["reducoes"].items())[:8]) or "—"),
        ]
        y = _lista(fig, y, f"Mudanças contra {anterior}", itens)

    setores = a.setores.head(12).iloc[::-1]
    altura = 0.03 * len(setores) + 0.04
    ax = fig.add_axes([0.32, y - altura - 0.02, 0.6, altura])
    posicoes = range(len(setores))
    ax.barh([p + 0.2 for p in posicoes], setores["carteira"], height=0.4, color=AZUL, label="Carteira")
    ax.barh([p - 0.2 for p in posicoes], setores["benchmark"], height=0.4, color=CINZA, label="Benchmark")
    ax.set_yticks(list(posicoes), [textwrap.shorten(s, 34) for s in setores.index], fontsize=7.5)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _pct(v, 0)))
    ax.set_title("Exposição setorial (Subsetor Bovespa)", fontsize=10, loc="left", x=-0.42)
    ax.legend(fontsize=7.5, frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)

    _lista(fig, y - altura - 0.09, "Avisos", a.avisos)
    pdf.savefig(fig)
    plt.close(fig)


def gerar_pdf(alocacao, destino: Path) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(destino) as pdf:
        _pagina_carteira(pdf, alocacao)
        _pagina_mudancas(pdf, alocacao)
        info = pdf.infodict()
        info["Title"] = f"ADDA — carteira de {alocacao.mes:%Y-%m}"
        info["Author"] = "ADDA"
    return destino
