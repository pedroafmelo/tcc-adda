"""Testes de estacionariedade (ADF e KPSS) das 8 entradas do Sparse Jump Model,
na janela de treino do regime (até 2021-12). Gera resultado.md e resultado.csv.

ADF: H0 = raiz unitária (rejeitar -> estacionária). KPSS: H0 = estacionária em
torno de uma constante (não rejeitar -> estacionária). O p do KPSS vem de uma
tabela que só vai de 0,01 a 0,10: nas bordas ele é reportado como "<= 0,01" ou
">= 0,10". Uso (da raiz): uv run python -m analises.adf_kpss.rodar"""

from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd
from statsmodels.tsa.stattools import adfuller, kpss

from mega_brain import painel
from regime import dados, sjm

AQUI = Path(__file__).resolve().parent


def _p_kpss(p: float) -> str:
    if p >= 0.1:
        return "≥ 0,10"
    if p <= 0.01:
        return "≤ 0,01"
    return f"{p:.3f}".replace(".", ",")


def _p_adf(p: float) -> str:
    return "< 0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")


def rodar() -> pd.DataFrame:
    serie = dados.extrair_serie_mercado(painel.construir_painel()).loc[: sjm.FIM_TREINO]
    linhas = []
    for coluna in serie.columns:
        x = serie[coluna].dropna()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # aviso de p fora da tabela do KPSS
            p_adf = adfuller(x, autolag="AIC")[1]
            p_kpss = kpss(x, regression="c", nlags="auto")[1]
        adf_ok, kpss_ok = p_adf < 0.05, p_kpss > 0.05
        conclusao = "estacionária" if adf_ok and kpss_ok else ("não estacionária" if not adf_ok and not kpss_ok else "inconclusiva")
        linhas.append({"variavel": coluna, "p_adf": p_adf, "p_kpss": p_kpss, "conclusao": conclusao})
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(AQUI / "resultado.csv", index=False)

    md = [
        "# Estacionariedade das entradas do SJM", "",
        f"Janela de treino do regime: {serie.index.min():%m/%Y} a {serie.index.max():%m/%Y} ({len(serie)} meses).",
        "ADF: H0 = raiz unitária. KPSS: H0 = estacionária (constante). Estacionária = ADF rejeita",
        "(p < 0,05) e KPSS não rejeita (p > 0,05); inconclusiva = os testes discordam.", "",
        "| Variável | ADF (p) | KPSS (p) | Conclusão |", "|---|---|---|---|",
        *[f"| {l.variavel} | {_p_adf(l.p_adf)} | {_p_kpss(l.p_kpss)} | {l.conclusao} |" for l in tabela.itertuples()], "",
    ]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return tabela


if __name__ == "__main__":
    print(rodar().to_string(index=False))
