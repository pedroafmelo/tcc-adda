"""Figuras da seção Resultados do banner do ENEX 2026 (90 × 120 cm).

As figuras são geradas no tamanho físico em que serão impressas, então os
tamanhos de fonte abaixo são os pontos reais no papel — nada de reduzir a
imagem depois de colar no banner, senão o texto volta a ficar ilegível.

- banner_grafico: retorno acumulado, melhor estratégia × Ibovespa
- banner_destaques: três números-chave que substituem a tabela de estratégias
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / "alocacao" / "resultados" / "comparacao_run_backtest.json"
SAIDA = RAIZ / "relatorio"

CM = 1 / 2.54
LARGURA_CM = 37  # largura útil da caixa Resultados no banner

DESTAQUE = "combined_com_regime"
# Cores tiradas do banner: marinho dos ícones/texto e laranja do selo "Objetivo"
COR_DESTAQUE = "#162e58"
COR_AREA = "#57a5d0"  # azul-claro do selo "Conclusão"
COR_IBOV = "#e95b2b"
COR_CONTEXTO = "#c3ccd6"
TINTA = "#1d3e60"
TINTA_SECUNDARIA = "#506984"
TINTA_APAGADA = "#8597a9"
GRADE = "#dee2e7"
FUNDO_CARTAO = "#eef1f6"

plt.rcParams.update({
    "font.family": "Helvetica Neue",
    "xtick.color": TINTA_SECUNDARIA,
    "ytick.color": TINTA_SECUNDARIA,
})


def carregar() -> dict:
    with open(ENTRADA) as f:
        return json.load(f)


def acumulados(dados: dict) -> tuple[pd.DataFrame, pd.Series]:
    """Retornos acumulados, ancorados em 0% no mês anterior ao início."""
    mensal = pd.DataFrame({k: v["retorno_mensal"] for k, v in dados["estrategias"].items()})
    mensal["ibovespa"] = pd.Series(dados["ibovespa"]["retorno_mensal"])
    mensal.index = pd.to_datetime(mensal.index)

    acumulado = (1 + mensal).cumprod() - 1
    ancora = acumulado.index[0] - pd.DateOffset(months=1)
    acumulado.loc[ancora] = 0.0
    acumulado = acumulado.sort_index()

    return acumulado.drop(columns="ibovespa"), acumulado["ibovespa"]


def grafico(estrategias: pd.DataFrame, ibov: pd.Series) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(LARGURA_CM * CM, 21 * CM))
    fig.patch.set_facecolor("white")
    fig.subplots_adjust(left=0.10, right=0.76, top=0.86, bottom=0.11)

    # Contexto: demais configurações em cinza, por baixo
    for nome in estrategias.columns.drop(DESTAQUE):
        ax.plot(estrategias.index, estrategias[nome], color=COR_CONTEXTO, lw=2,
                solid_capstyle="round", zorder=2)

    ax.axhline(0, color=TINTA_SECUNDARIA, lw=1.2, zorder=1)
    ax.plot(ibov.index, ibov, color=COR_IBOV, lw=3.5, solid_capstyle="round", zorder=3)

    destaque = estrategias[DESTAQUE]
    ax.fill_between(destaque.index, 0, destaque, where=destaque >= 0,
                    color=COR_AREA, alpha=0.14, lw=0, zorder=2)
    ax.plot(destaque.index, destaque, color=COR_DESTAQUE, lw=5,
            solid_capstyle="round", zorder=4)

    # Marcadores e rótulos diretos no último ponto
    fim = destaque.index[-1]
    for serie, cor in [(destaque, COR_DESTAQUE), (ibov, COR_IBOV)]:
        ax.scatter([fim], [serie.iloc[-1]], s=220, color=cor, edgecolor="white",
                   linewidth=3, zorder=5)

    x = fim + pd.Timedelta(days=30)
    rotulos = [
        (destaque.iloc[-1] + 0.03, f"+{destaque.iloc[-1]:.0%}", 50, "bold", TINTA),
        (destaque.iloc[-1] - 0.10, "LSTM + regime", 24, "normal", TINTA_SECUNDARIA),
        (ibov.iloc[-1] + 0.05, f"+{ibov.iloc[-1]:.0%}", 38, "bold", TINTA),
        (ibov.iloc[-1] - 0.07, "Ibovespa", 24, "normal", TINTA_SECUNDARIA),
        (-0.22, "Demais\nestratégias", 22, "normal", TINTA_APAGADA),
    ]
    for y, texto, tamanho, peso, cor in rotulos:
        ax.annotate(texto, (x, y), va="center", fontsize=tamanho, fontweight=peso,
                    color=cor, annotation_clip=False, linespacing=1.1)

    # Eixos recessivos
    for lado in ax.spines.values():
        lado.set_visible(False)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0, decimals=0))
    ax.yaxis.set_major_locator(mticker.MultipleLocator(0.4))
    ax.grid(axis="y", color=GRADE, lw=1.2)
    ax.tick_params(axis="both", length=0, pad=12, labelsize=24)
    ax.set_xlim(destaque.index[0], fim + pd.Timedelta(days=10))

    inicio = destaque.index[0]
    anos = pd.date_range(f"{inicio.year}-01-01", f"{fim.year}-01-01", freq="YS")
    ax.set_xticks(anos)
    ax.set_xticklabels([a.year for a in anos])

    meses = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
    periodo = f"{meses[inicio.month - 1]}/{inicio.year} – {meses[fim.month - 1]}/{fim.year}"
    fig.text(0.10, 0.93, f"Retorno acumulado (bruto), {periodo}",
             fontsize=28, fontweight="bold", color=TINTA, va="center")

    return fig


def destaques(dados: dict) -> plt.Figure:
    """Três cartões com os números-chave da melhor estratégia contra o Ibovespa."""
    melhor = dados["estrategias"][DESTAQUE]
    ibov = dados["ibovespa"]
    cartoes = [
        ("Retorno acumulado", f"+{melhor['acumulado_bruto']:.0%}",
         f"Ibovespa: +{ibov['acumulado_bruto']:.0%}"),
        ("Índice de Sharpe", f"{melhor['sharpe_bruto']:.2f}".replace(".", ","),
         f"Ibovespa: {ibov['sharpe_bruto']:.2f}".replace(".", ",").replace("-", "−")),
        ("Maior queda (drawdown)", f"{melhor['max_drawdown']:.1%}".replace(".", ",").replace("-", "−"),
         f"Ibovespa: {ibov['max_drawdown']:.1%}".replace(".", ",").replace("-", "−")),
    ]

    fig = plt.figure(figsize=(LARGURA_CM * CM, 8.5 * CM))
    fig.patch.set_facecolor("white")
    largura, folga = 0.32, 0.02
    for i, (rotulo, valor, comparacao) in enumerate(cartoes):
        x0 = i * (largura + folga)
        fig.patches.append(plt.Rectangle(
            (x0, 0.04), largura, 0.92, transform=fig.transFigure,
            facecolor=FUNDO_CARTAO, edgecolor="none", zorder=0,
        ))
        # Faixa marinho liga o cartão à linha da estratégia no gráfico
        fig.patches.append(plt.Rectangle(
            (x0, 0.04), 0.008, 0.92, transform=fig.transFigure,
            facecolor=COR_DESTAQUE, edgecolor="none", zorder=1,
        ))
        fig.text(x0 + 0.035, 0.80, rotulo, fontsize=22, color=TINTA_SECUNDARIA, va="center")
        fig.text(x0 + 0.035, 0.48, valor, fontsize=58, fontweight="bold",
                 color=TINTA, va="center")
        fig.text(x0 + 0.035, 0.17, comparacao, fontsize=22, color=TINTA_SECUNDARIA,
                 va="center")

    return fig


def main() -> None:
    dados = carregar()
    estrategias, ibov = acumulados(dados)

    for nome, fig in [("banner_grafico", grafico(estrategias, ibov)),
                      ("banner_destaques", destaques(dados))]:
        fig.savefig(SAIDA / f"{nome}.png", dpi=300, facecolor="white")
        fig.savefig(SAIDA / f"{nome}.svg", facecolor="white")
        plt.close(fig)


if __name__ == "__main__":
    main()
