"""Gráficos Plotly do dashboard, com a mesma paleta das figuras do artigo
(relatorio/figuras.py) e vírgula decimal."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from relatorio.figuras import CORES

PALETA = CORES + ["#c99a06", "#1a9fb0", "#8c564b", "#d16ba5"]
TEXTO, SECUNDARIO, GRADE = "#0b0b0b", "#52514e", "#e4e3df"
FONTE = "Inter, -apple-system, 'Segoe UI', Roboto, sans-serif"


def _layout(fig: go.Figure, altura: int = 380, **extra) -> go.Figure:
    eixo = dict(gridcolor=GRADE, linecolor=GRADE, zerolinecolor="#c9c8c3", tickfont=dict(color=SECUNDARIO))
    padrao = dict(
        template="none", height=altura, separators=",.", colorway=PALETA,
        font=dict(family=FONTE, size=13, color=TEXTO), paper_bgcolor="white", plot_bgcolor="white",
        margin=dict(l=56, r=20, t=24, b=40), hoverlabel=dict(font_family=FONTE),
        legend=dict(orientation="h", yanchor="top", y=-0.12, x=0, font=dict(size=12)),
        xaxis=eixo, yaxis=eixo,
    )
    fig.update_layout(**(padrao | extra))
    return fig


def _cores(nomes: list[str], destaque: list[str] | None) -> dict[str, str]:
    """Destaques com as cores fortes (azul, laranja, preto), na ordem de `destaque`;
    o resto com a paleta restante -- a cor de uma estratégia não depende da posição na tabela."""
    fortes = dict(zip(destaque or [], [PALETA[0], PALETA[1], PALETA[3]]))
    resto = iter([c for c in PALETA if c not in fortes.values()] * 2)
    return {nome: fortes.get(nome) or next(resto) for nome in nomes}


def _linhas(curvas: dict[str, pd.Series], destaque: list[str] | None, formato: str) -> go.Figure:
    fig = go.Figure()
    cores = _cores(list(curvas), destaque)
    for nome, y in curvas.items():
        cor = cores[nome]
        visivel = True if destaque is None or nome in destaque else "legendonly"
        fig.add_trace(go.Scatter(x=y.index, y=y.values, name=nome, mode="lines", visible=visivel,
                                 line=dict(color=cor, width=2.4 if nome in (destaque or []) else 1.6),
                                 hovertemplate=f"%{{y:{formato}}}<extra>{nome}</extra>"))
    return _layout(fig, hovermode="x unified", yaxis_tickformat=".0%")


def acumulado(series: dict[str, pd.Series], destaque: list[str] | None = None) -> go.Figure:
    """Retorno acumulado; fora de `destaque`, a série começa escondida (clique na legenda)."""
    return _linhas({nome: (1 + s).cumprod() - 1 for nome, s in series.items()}, destaque, ".1%")


def drawdown(series: dict[str, pd.Series], destaque: list[str] | None = None) -> go.Figure:
    curvas = {}
    for nome, s in series.items():
        valor = (1 + s).cumprod()
        curvas[nome] = valor / valor.cummax() - 1
    return _linhas(curvas, destaque, ".1%")


def ic(qualidade: dict, rotulos: tuple[str, str]) -> go.Figure:
    """IC médio por configuração: janela toda × subperíodo (rótulos de `dados.rotulos`)."""
    from adda.dashboard.dados import NOMES

    configs = [c for c in NOMES if c in qualidade]
    fig = go.Figure()
    for (chave, rotulo), cor in zip((("janela_toda", rotulos[0]), ("holdout_2025_2026", rotulos[1])), PALETA):
        fig.add_trace(go.Bar(x=[NOMES[c] for c in configs], y=[qualidade[c][chave]["ic_medio"] for c in configs],
                             name=rotulo, marker_color=cor, hovertemplate="%{y:.4f}<extra>" + rotulo + "</extra>"))
    return _layout(fig, altura=320, barmode="group", yaxis_tickformat=".3f")


def histograma(valores: pd.Series, original: float, titulo: str, formato: str = ".0%") -> go.Figure:
    """Distribuição das permutações com a linha vertical do resultado original."""
    fig = go.Figure(go.Histogram(x=valores, nbinsx=20, marker_color=PALETA[2], opacity=0.75, name="permutações",
                                 hovertemplate="%{x}<br>%{y} sementes<extra></extra>"))
    fig.add_shape(type="line", x0=original, x1=original, y0=0, y1=1, yref="paper", line=dict(color=PALETA[0], width=3))
    fig.add_annotation(x=original, y=1, yref="paper", text="original", showarrow=False, yanchor="bottom",
                       font=dict(color=PALETA[0], size=12))
    return _layout(fig, altura=260, title=dict(text=titulo, font=dict(size=13), x=0, y=0.98),
                   xaxis_tickformat=formato, showlegend=False, margin=dict(l=48, r=16, t=40, b=36), bargap=0.05)


def pesos(carteira: pd.Series, benchmark: pd.Series, n: int = 20) -> go.Figure:
    """Barras horizontais dos `n` maiores pesos da carteira contra o peso no Ibovespa."""
    ativos = carteira[carteira > 1e-6].sort_values(ascending=False).index[:n][::-1]
    fig = go.Figure()
    for nome, serie, cor in (("ADDA", carteira, PALETA[0]), ("Ibovespa", benchmark, PALETA[2])):
        fig.add_trace(go.Bar(y=list(ativos), x=serie.reindex(ativos).fillna(0.0).values, name=nome, orientation="h",
                             marker_color=cor, hovertemplate="%{x:.2%}<extra>" + nome + "</extra>"))
    return _layout(fig, altura=max(320, 26 * len(ativos) + 80), barmode="group", xaxis_tickformat=".0%",
                   margin=dict(l=72, r=20, t=16, b=40), bargap=0.25)


def setores(tabela: pd.DataFrame) -> go.Figure:
    """Exposição setorial (carteira × Ibovespa)."""
    tabela = tabela.sort_values("carteira")
    rotulos = [str(s)[:1].upper() + str(s)[1:] for s in tabela.index]
    fig = go.Figure()
    for coluna, nome, cor in (("carteira", "ADDA", PALETA[0]), ("benchmark", "Ibovespa", PALETA[2])):
        fig.add_trace(go.Bar(y=rotulos, x=tabela[coluna].values, name=nome, orientation="h", marker_color=cor,
                             hovertemplate="%{x:.1%}<extra>" + nome + "</extra>"))
    fig = _layout(fig, altura=max(320, 24 * len(tabela) + 80), barmode="group", xaxis_tickformat=".0%",
                  margin=dict(l=20, r=20, t=16, b=40), bargap=0.25)
    fig.update_yaxes(automargin=True)  # nomes de setor longos não são cortados
    return fig
