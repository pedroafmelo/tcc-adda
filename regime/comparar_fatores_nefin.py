"""Compara os fatores próprios (data_extraction/fatores.py) com os do NEFIN no
período em comum -- material da seção de metodologia do TCC, não entra na
esteira. Gera: retorno acumulado por fator (próprio vs NEFIN) e heatmap
cruzado próprio × NEFIN das correlações dos retornos mensais (a diagonal é a
concordância de cada fator com o seu par)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from mega_brain import painel as painel_mod
from relatorio import estilo_tcc

SAIDA = Path(__file__).resolve().parent / "resultados_v2"
NEFIN_CSV = painel_mod.DATA_RAW / "others" / "nefin_factors.csv"
FATORES = ["Mkt-Rf", "SMB", "HML", "WML", "IML"]  # o NEFIN não publica o BAB


def _mensal(diario: pd.DataFrame) -> pd.DataFrame:
    """Retornos diários (índice data) -> retorno composto por mês (índice = 1º dia do mês)."""
    meses = pd.DatetimeIndex(diario.index).to_period("M").to_timestamp()
    return (1 + diario).groupby(meses).prod() - 1


def carregar_pares() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(próprio, nefin) mensais, só os fatores de FATORES, no período em comum.
    O último mês da série que termina antes é descartado (pode estar parcial)."""
    bruto = pd.read_parquet(painel_mod._ultimo_arquivo(painel_mod.DATA_RAW / "fatores", "fatores_*.parquet"))
    proprio = bruto.pivot(index="data", columns="fator", values="retorno")[FATORES]

    nefin = pd.read_csv(NEFIN_CSV, index_col=0, parse_dates=["Date"]).set_index("Date")
    nefin = nefin.rename(columns={"Rm_minus_Rf": "Mkt-Rf"})[FATORES]

    fim = min(proprio.index.max(), nefin.index.max()).to_period("M").to_timestamp() - pd.DateOffset(months=1)
    proprio_m, nefin_m = _mensal(proprio), _mensal(nefin)
    comum = proprio_m.index.intersection(nefin_m.index)
    comum = comum[comum <= fim]
    return proprio_m.loc[comum], nefin_m.loc[comum]


def grafico_acumulado(proprio: pd.DataFrame, nefin: pd.DataFrame, caminho: Path) -> None:
    """Um fator por painel: valor de R$ 1 aplicado no fator, próprio vs NEFIN."""
    estilo_tcc.aplicar_estilo()
    fig, eixos = plt.subplots(2, 3, figsize=(estilo_tcc.LARGURA_TEXTO, 4.6), sharex=True)
    for eixo, fator in zip(eixos.flat, FATORES):
        eixo.axhline(1, color=estilo_tcc.TEXTO_SECUNDARIO, lw=0.6)
        eixo.plot((1 + proprio[fator]).cumprod(), color=estilo_tcc.SERIES[0], label="Fatores próprios")
        eixo.plot((1 + nefin[fator]).cumprod(), color=estilo_tcc.SERIES[1], ls="--", label="NEFIN")
        eixo.set_title(fator, loc="left")
    for eixo in eixos.flat[len(FATORES):]:
        eixo.set_visible(False)
    eixos[0, 2].tick_params(labelbottom=True)  # sem painel embaixo dele
    eixos[0, 0].xaxis.set_major_locator(mdates.YearLocator(4))  # três colunas: rótulo a cada 4 anos (eixo x compartilhado)
    for eixo in eixos[:, 0]:
        eixo.set_ylabel("Valor acumulado (R\\$ 1)")
    linhas, rotulos = eixos[0, 0].get_legend_handles_labels()
    fig.legend(linhas, rotulos, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    estilo_tcc.salvar(fig, caminho)
    plt.close(fig)


def correlacao_cruzada(proprio: pd.DataFrame, nefin: pd.DataFrame) -> pd.DataFrame:
    """Linhas = fatores próprios, colunas = fatores NEFIN."""
    return pd.DataFrame(
        {n: {p: proprio[p].corr(nefin[n]) for p in FATORES} for n in FATORES}
    ).loc[FATORES, FATORES]


def grafico_heatmap(corr: pd.DataFrame, caminho: Path) -> None:
    """Correlação dos retornos mensais: próprios nas linhas, NEFIN nas colunas
    (diagonal em negrito = cada fator contra o seu par)."""
    estilo_tcc.aplicar_estilo()
    fig, eixo = plt.subplots(figsize=(4.6, 3.8))
    img = eixo.imshow(corr.values, cmap=estilo_tcc.DIVERGENTE, vmin=-1, vmax=1)
    eixo.grid(False)
    eixo.set_xticks(range(len(FATORES)), FATORES)
    eixo.set_yticks(range(len(FATORES)), FATORES)
    eixo.set_xlabel("Fatores NEFIN")
    eixo.set_ylabel("Fatores próprios")
    eixo.tick_params(length=0)
    for i in range(len(FATORES)):
        for j in range(len(FATORES)):
            valor = corr.iat[i, j]
            eixo.text(j, i, estilo_tcc.numero(valor), ha="center", va="center",
                      color="white" if abs(valor) > 0.6 else estilo_tcc.TEXTO)
    barra = fig.colorbar(img, ax=eixo, shrink=0.85, ticks=[-1, -0.5, 0, 0.5, 1])
    barra.set_label("Correlação")
    barra.outline.set_linewidth(0.6)
    estilo_tcc.salvar(fig, caminho)
    plt.close(fig)


def rodar() -> pd.DataFrame:
    proprio, nefin = carregar_pares()
    corr = correlacao_cruzada(proprio, nefin)

    SAIDA.mkdir(parents=True, exist_ok=True)
    grafico_acumulado(proprio, nefin, SAIDA / "fatores_vs_nefin_acumulado")
    grafico_heatmap(corr, SAIDA / "fatores_vs_nefin_heatmap")

    inicio, fim = proprio.index.min(), proprio.index.max()
    diagonal = ", ".join(f"{f} {corr.loc[f, f]:.2f}" for f in FATORES)
    texto = (
        "# Fatores próprios vs NEFIN\n\n"
        f"Período em comum: {inicio:%m/%Y} a {fim:%m/%Y} ({len(proprio)} meses, retornos mensais compostos).\n\n"
        f"Correlação de cada fator próprio com o seu par do NEFIN: {diagonal}.\n\n"
        "![Retorno acumulado](fatores_vs_nefin_acumulado.png)\n\n"
        "![Correlação cruzada](fatores_vs_nefin_heatmap.png)\n"
    )
    (SAIDA / "fatores_vs_nefin.md").write_text(texto, encoding="utf-8")
    return corr


if __name__ == "__main__":
    print(rodar().round(3).to_string())
