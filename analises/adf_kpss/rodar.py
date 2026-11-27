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


ESPECIFICACAO = {"c": "constante", "ct": "constante + tendência"}


def _testar(x: pd.Series, regressao: str) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # aviso de p fora da tabela do KPSS
        _, p_adf, lags_adf, *_ = adfuller(x, regression=regressao, autolag="AIC")
        _, p_kpss, lags_kpss, _ = kpss(x, regression=regressao, nlags="auto")
    adf_ok, kpss_ok = p_adf < 0.05, p_kpss > 0.05
    conclusao = "estacionária" if adf_ok and kpss_ok else ("não estacionária" if not adf_ok and not kpss_ok else "inconclusiva")
    return {"especificacao": ESPECIFICACAO[regressao], "p_adf": p_adf, "lags_adf": lags_adf,
            "p_kpss": p_kpss, "lags_kpss": lags_kpss, "conclusao": conclusao}


def rodar() -> pd.DataFrame:
    panel = painel.construir_painel()
    serie = dados.extrair_serie_mercado(panel).loc[: sjm.FIM_TREINO]
    linhas = [{"variavel": c, "forma": "entrada do SJM", **_testar(serie[c].dropna(), "c")} for c in serie.columns]
    # o "antes" das 3 transformações: nível, nos mesmos meses; com tendência porque o argumento é tendência secular
    nivel = panel[dados.COLUNAS_VARIACAO].groupby(level="data").mean().reindex(serie.index)
    linhas += [{"variavel": c, "forma": "nível (antes da variação)", **_testar(nivel[c].dropna(), r)}
               for c in dados.COLUNAS_VARIACAO for r in ("c", "ct")]
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(AQUI / "resultado.csv", index=False)

    md = [
        "# Estacionariedade das entradas do SJM", "",
        f"Janela de treino do regime: {serie.index.min():%m/%Y} a {serie.index.max():%m/%Y} ({len(serie)} meses).",
        "ADF: H0 = raiz unitária; defasagens escolhidas por AIC até 12·(n/100)^(1/4) (padrão do statsmodels).",
        "KPSS: H0 = estacionária em torno da mesma especificação; janela de Newey-West automática (Hobijn et al., 1998).",
        "Estacionária = ADF rejeita (p < 0,05) e KPSS não rejeita (p > 0,05); inconclusiva = os testes discordam.",
        "As 3 últimas variáveis aparecem também em nível, antes da variação mês a mês que entra no SJM.", "",
        "| Variável | Forma | Especificação | ADF (p) | Defas. ADF | KPSS (p) | Defas. KPSS | Conclusão |",
        "|---|---|---|---|---|---|---|---|",
        *[f"| {l.variavel} | {l.forma} | {l.especificacao} | {_p_adf(l.p_adf)} | {l.lags_adf} | {_p_kpss(l.p_kpss)} | "
          f"{l.lags_kpss} | {l.conclusao} |" for l in tabela.itertuples()], "",
    ]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return tabela


if __name__ == "__main__":
    print(rodar().to_string(index=False))
