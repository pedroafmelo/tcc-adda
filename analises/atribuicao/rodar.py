"""Atribuição de performance por fatores (objetivo específico 4 do TCC).

Regride o retorno mensal de cada carteira, em excesso ao CDI, nos fatores
brasileiros de elaboração própria (metodologia NEFIN): Carhart (Mkt-Rf, SMB,
HML, WML) e estendido (+ IML, BAB). Também regride o retorno ATIVO das views
(carteira − BL sem views, com o mesmo regime): alfa e betas dessa regressão
são a diferença entre os da carteira e os da referência, mas com o erro-padrão
certo para a diferença (as duas séries andam juntas). Bruto e líquido de
20 bps por perna; t de Newey-West (mesma regra de defasagens do IC).

Convenção de datas (a do backtest): retorno[t] = retorno do mês t+1 (carteira
formada com dados até o fim do mês t). Fatores e CDI do mês t+1 entram na
linha t (shift(-1)); a regressão do Ibovespa no Mkt-Rf confere o alinhamento.
As carteiras são refeitas com as funções da esteira e conferidas contra
`comparacao_run_backtest.json` (mesmo retorno bruto mês a mês).
Uso (da raiz): uv run python -m analises.atribuicao.rodar"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

import run_backtest
from adda import configuracao as cfgmod
from alocacao import backtest, covariancia, executar_comparacao, previsoes_finais
from mega_brain import painel
from relatorio import tempos

AQUI = Path(__file__).resolve().parent
FATORES = sorted((AQUI.parent.parent / "data" / "raw" / "fatores").glob("fatores_*.parquet"))[-1]
MODELOS = {"carhart": ["Mkt-Rf", "SMB", "HML", "WML"], "estendido": ["Mkt-Rf", "SMB", "HML", "WML", "IML", "BAB"]}
NOMES = {"baseline": "BL Baseline (RF)", "structured": "BL Structured (GRU, sem views)", "dspy": "BL DSPy (GRU)",
         "combined": "BL Combined (XGBoost)", "referencia": "BL sem views (referência)", "ibovespa": "Ibovespa"}


def fatores_mensais() -> pd.DataFrame:
    """Retornos diários dos fatores compostos por mês do calendário (rótulo = 1º dia do mês)."""
    diario = pd.read_parquet(FATORES).pivot(index="data", columns="fator", values="retorno")
    assert diario.abs().median().max() < 0.05, "fatores parecem estar em %, não em decimal"
    return (1 + diario).resample("MS").prod() - 1


def regredir(y: pd.Series, X: pd.DataFrame) -> dict:
    dados = pd.concat([y.rename("y"), X], axis=1).dropna()
    n = len(dados)
    defasagens = int(np.floor(4 * (n / 100) ** (2 / 9)))
    fit = sm.OLS(dados["y"], sm.add_constant(dados[X.columns])).fit(cov_type="HAC", cov_kwds={"maxlags": defasagens})
    return {"n": n, "r2": fit.rsquared, "p_alfa": fit.pvalues["const"],
            **{f"b_{k}": v for k, v in fit.params.items()}, **{f"t_{k}": v for k, v in fit.tvalues.items()}}


def carteiras(panel: pd.DataFrame) -> dict[str, dict[str, pd.Series]]:
    """Retorno bruto e líquido de cada carteira BL (4 configs + referência sem views, com e sem regime)."""
    configuracao = json.loads(previsoes_finais.CONFIGURACAO_FINAL.read_text(encoding="utf-8"))
    params = cfgmod.carregar().alocacao  # oficial (v7): volatilidade residual nas views
    oficial = json.loads(run_backtest.RESULTADOS_JSON.read_text(encoding="utf-8"))["estrategias"]
    previsoes = previsoes_finais.gerar_previsoes(panel)
    retorno_futuro = covariancia.retorno_futuro_bruto(panel)
    series = {}
    for config in [*run_backtest.CONFIGS, "referencia"]:
        for com_regime in (True, False):
            sem_views = config == "referencia"  # IC 0 -> nenhuma view: BL = prior de equilíbrio
            pesos = backtest.run_backtest(
                None if sem_views else previsoes[config], panel, com_regime=com_regime, peso_maximo=0.10,
                regime_resultados_dir=run_backtest.REGIME_V2 if com_regime else None,
                ic=0.0 if sem_views else configuracao["modelos"][config]["ic_validacao"], params=params,
            )
            bruto = backtest.retorno_carteira(pesos, retorno_futuro)
            liquido = backtest.retorno_liquido_de_custo(bruto, backtest.turnover_mensal(pesos), executar_comparacao.CUSTO_BPS)
            chave = f"{config}_{'com' if com_regime else 'sem'}_regime"
            if not sem_views:  # tem de ser a mesma carteira da avaliação oficial
                esperado = pd.Series(oficial[chave]["retorno_mensal"])
                esperado.index = pd.to_datetime(esperado.index)
                assert np.allclose(bruto.reindex(esperado.index), esperado, atol=1e-6), f"{chave} difere do oficial"
            series[chave] = {"bruto": bruto, "liquido": liquido}
    for regime in ("com", "sem"):  # Structured ficou sem views (IC <= 0): tem de ser igual à referência
        assert np.allclose(series[f"structured_{regime}_regime"]["bruto"], series[f"referencia_{regime}_regime"]["bruto"])
    return series


def rodar() -> pd.DataFrame:
    panel = painel.construir_painel()
    series = carteiras(panel)
    indice = series["referencia_com_regime"]["bruto"].index
    adiante = lambda s: s.shift(-1).reindex(indice)  # noqa: E731 -- valor do mês t+1 na linha t
    X = adiante(fatores_mensais())
    cdi = panel["cdi"].groupby(level="data").first() / 100
    rf = adiante(cdi)
    ibov = pd.Series(json.loads(run_backtest.RESULTADOS_JSON.read_text(encoding="utf-8"))["ibovespa"]["retorno_mensal"])
    ibov.index = pd.to_datetime(ibov.index)

    # alinhamento: o Ibovespa tem de ser explicado pelo fator mercado do MESMO mês
    r2_certo = regredir(ibov - rf, X[["Mkt-Rf"]])["r2"]
    r2_errado = regredir(ibov - cdi.reindex(indice), fatores_mensais().reindex(indice)[["Mkt-Rf"]])["r2"]
    assert r2_certo > 0.7 and r2_certo > r2_errado, f"alinhamento suspeito: R² {r2_certo:.2f} contra {r2_errado:.2f}"

    linhas = []
    for modelo, cols in MODELOS.items():
        linhas.append({"carteira": "ibovespa", "regime": "—", "custo": "bruto", "modelo": modelo, "tipo": "total",
                       **regredir(ibov - rf, X[cols])})
        for chave, por_custo in series.items():
            config, regime = chave.split("_")[0], chave.split("_")[1]
            for custo, serie in por_custo.items():
                base = {"carteira": config, "regime": regime, "custo": custo, "modelo": modelo}
                linhas.append({**base, "tipo": "total", **regredir(serie - rf, X[cols])})
                ativo = serie - series[f"referencia_{regime}_regime"][custo]
                if ativo.abs().max() > 0:  # sem views (referência, Structured) o retorno ativo é zero
                    linhas.append({**base, "tipo": "ativo", **regredir(ativo, X[cols])})
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(AQUI / "resultado.csv", index=False)
    escrever(tabela, r2_certo, r2_errado)
    return tabela


def escrever(t: pd.DataFrame, r2_certo: float, r2_errado: float) -> None:
    v = lambda x, fmt="+.2f": format(x, fmt).replace(".", ",").replace("-", "−")  # noqa: E731
    coef = lambda r, k: f"{v(r[f'b_{k}'])} ({v(r[f't_{k}'])})"  # noqa: E731
    alfa = lambda r: f"{v(r['b_const'] * 100)} ({v(r['t_const'])})"  # noqa: E731 -- % ao mês
    filtro = lambda **kw: t.loc[np.logical_and.reduce([t[k] == val for k, val in kw.items()])]  # noqa: E731

    md = [
        "# Atribuição de performance por fatores (v7)", "",
        "Gerado por `rodar.py`. Retorno mensal em excesso ao CDI regredido nos fatores próprios (metodologia",
        f"NEFIN, `{FATORES.relative_to(AQUI.parent.parent)}`). Carteiras formadas de jan/2022 a mai/2026",
        "(retornos de fev/2022 a jun/2026, 53 meses). Coeficiente (t de Newey-West); α em % ao mês.",
        f"Conferência do alinhamento: R² do Ibovespa no Mkt-Rf = {v(r2_certo, '.2f')} (mês certo) contra {v(r2_errado, '.2f')} (mês errado).",
        "Carteiras BL refeitas com a esteira e conferidas mês a mês contra `comparacao_run_backtest.json`.", "",
        "## 1. Carhart, retorno total, líquido de custos", "",
        "| Carteira | Regime | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² |", "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in filtro(modelo="carhart", tipo="total").query("custo == 'liquido' or carteira == 'ibovespa'").iterrows():
        md.append(f"| {NOMES[r.carteira]} | {r.regime} | {alfa(r)} | {coef(r, 'Mkt-Rf')} | {coef(r, 'SMB')} | "
                  f"{coef(r, 'HML')} | {coef(r, 'WML')} | {v(r.r2, '.2f')} |")
    md += [
        "", "## 2. Carhart, retorno ATIVO das views (carteira − BL sem views, mesmo regime)", "",
        "O que as views acrescentam à referência. α e betas = diferença entre os da carteira e os da referência.", "",
        "| Carteira | Regime | α líquido % a.m. (t) | α bruto % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    ativos = filtro(modelo="carhart", tipo="ativo")
    for _, r in ativos.query("custo == 'liquido' and carteira != 'structured'").iterrows():
        b = ativos.query(f"custo == 'bruto' and carteira == '{r.carteira}' and regime == '{r.regime}'").iloc[0]
        md.append(f"| {NOMES[r.carteira]} | {r.regime} | {alfa(r)} | {alfa(b)} | {coef(r, 'Mkt-Rf')} | {coef(r, 'SMB')} | "
                  f"{coef(r, 'HML')} | {coef(r, 'WML')} | {v(r.r2, '.2f')} |")
    md += [
        "", "Structured fica de fora: sem views, o retorno ativo é zero.", "",
        "## 3. Modelo estendido (+ IML, BAB), retorno total, líquido, com regime", "",
        "| Carteira | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | IML | BAB | R² |", "|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r in filtro(modelo="estendido", tipo="total").query("(custo == 'liquido' and regime == 'com') or carteira == 'ibovespa'").iterrows():
        md.append(f"| {NOMES[r.carteira]} | {alfa(r)} | {coef(r, 'Mkt-Rf')} | {coef(r, 'SMB')} | {coef(r, 'HML')} | "
                  f"{coef(r, 'WML')} | {coef(r, 'IML')} | {coef(r, 'BAB')} | {v(r.r2, '.2f')} |")
    md += ["", "Todas as combinações (bruto e líquido, com e sem regime, total e ativo, os dois modelos): `resultado.csv`.", ""]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        rodar()
    print((AQUI / "resultado.md").read_text())
