"""Figuras do backtest no estilo do artigo (relatorio/estilo_tcc.py): PDF vetorial + PNG."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from relatorio import estilo_tcc  # noqa: E402

CORES = ["#2a78d6", "#eb6834", "#7a7a7a", "#0b0b0b", "#3aa76d", "#a35cc8"]


def _legenda_abaixo(ax, ncol: int) -> None:
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=min(ncol, 4))  # mais de 4 não cabe na largura do texto


def retorno_acumulado(series: dict[str, pd.Series], destino: Path) -> None:
    estilo_tcc.aplicar_estilo()
    fig, ax = plt.subplots(figsize=(estilo_tcc.LARGURA_TEXTO, 3.0))
    for (nome, serie), cor in zip(series.items(), CORES):
        ax.plot(serie.index, (1 + serie).cumprod() - 1, label=nome, color=cor)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{estilo_tcc.numero(100 * v, 0)}%"))
    ax.set_ylabel("Retorno acumulado")
    _legenda_abaixo(ax, len(series))
    estilo_tcc.salvar(fig, destino)
    plt.close(fig)


def drawdown(series: dict[str, pd.Series], destino: Path) -> None:
    estilo_tcc.aplicar_estilo()
    fig, ax = plt.subplots(figsize=(estilo_tcc.LARGURA_TEXTO, 2.6))
    for (nome, serie), cor in zip(series.items(), CORES):
        acumulado = (1 + serie).cumprod()
        ax.plot(serie.index, acumulado / acumulado.cummax() - 1, label=nome, color=cor)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{estilo_tcc.numero(100 * v, 0)}%"))
    ax.set_ylabel("Drawdown")
    _legenda_abaixo(ax, len(series))
    estilo_tcc.salvar(fig, destino)
    plt.close(fig)


def pesos_top(pesos: pd.DataFrame, destino: Path, n: int = 10) -> None:
    """Área empilhada dos `n` ativos de maior peso médio; o resto em "Outros"."""
    estilo_tcc.aplicar_estilo()
    top = pesos.mean().sort_values(ascending=False).index[:n]
    dados = pesos[top].copy()
    dados["Outros"] = pesos.drop(columns=top).sum(axis=1)
    fig, ax = plt.subplots(figsize=(estilo_tcc.LARGURA_TEXTO, 3.2))
    cores = plt.get_cmap("tab20").colors[: len(top)] + ((0.85, 0.85, 0.85),)
    ax.stackplot(dados.index, dados.T.values, labels=dados.columns, colors=cores, linewidth=0)
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{estilo_tcc.numero(100 * v, 0)}%"))
    ax.set_ylabel("Peso na carteira")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=6)
    estilo_tcc.salvar(fig, destino)
    plt.close(fig)
