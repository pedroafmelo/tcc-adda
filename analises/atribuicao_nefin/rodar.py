"""Atribuição com os fatores OFICIAIS do NEFIN (c19) -- robustez da subseção 5.2.7.

Mesmas regressões de `analises/atribuicao` (Carhart: Mkt-Rf, SMB, HML, WML; t de
Newey-West, defasagens floor(4(n/100)^(2/9)) = 3 com 52-53 meses), com regime:
(1) retorno total líquido em excesso ao CDI e (2) retorno ativo líquido contra o BL
sem views. Muda só a fonte dos fatores: `nefin_factors_2026-12-03.csv`, baixado de
https://nefin.com.br/nefindata/risk-factors/nefin_factors.csv em 03/12/2026 (diário,
até 08/09/2026; compostos por mês). O excesso continua sendo sobre o CDI, como no texto.
As carteiras são as da v7 (refeitas e conferidas por `analises.atribuicao.rodar.carteiras`).
Também dá o t de MQO (erro-padrão clássico) do alfa ativo líquido da Combined.
Uso (da raiz): uv run python -m analises.atribuicao_nefin.rodar"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from adda import configuracao as cfgmod
from analises.atribuicao.rodar import NOMES, carteiras, fatores_mensais, regredir
from mega_brain import painel
from relatorio import tempos

AQUI = Path(__file__).resolve().parent
NEFIN = AQUI / "nefin_factors_2026-12-03.csv"
NEFIN_LOCAL = AQUI.parent.parent / "data" / "raw" / "others" / "nefin_factors.csv"  # cópia antiga (a da Figura do texto), até 02/06/2026
CARHART = ["Mkt-Rf", "SMB", "HML", "WML"]


def nefin_mensal(caminho: Path = NEFIN) -> pd.DataFrame:
    """Fatores diários do NEFIN compostos por mês (rótulo = 1º dia); só meses completos."""
    d = pd.read_csv(caminho, index_col=0, parse_dates=["Date"]).set_index("Date")
    d = d.rename(columns={"Rm_minus_Rf": "Mkt-Rf"})
    assert d[CARHART].abs().median().max() < 0.05, "NEFIN parece estar em %, não em decimal"
    ultimo = d.index.max()
    mensal = (1 + d).resample("MS").prod() - 1
    return mensal[mensal.index < ultimo.to_period("M").start_time]  # descarta o mês corrente incompleto


def rodar() -> str:
    cfgmod.aplicar(cfgmod.carregar())
    panel = painel.construir_painel()
    series = carteiras(panel)
    indice = series["referencia_com_regime"]["bruto"].index
    adiante = lambda s: s.shift(-1).reindex(indice)  # noqa: E731 -- valor do mês t+1 na linha t (convenção do backtest)
    fontes = {"próprios": adiante(fatores_mensais())[CARHART], "NEFIN": adiante(nefin_mensal())[CARHART],
              "NEFIN (cópia local)": adiante(nefin_mensal(NEFIN_LOCAL))[CARHART]}
    meses = fontes["NEFIN"].dropna().index
    cdi = adiante(panel["cdi"].groupby(level="data").first() / 100)

    linhas = []
    for config in ("baseline", "dspy", "combined", "referencia"):
        total = series[f"{config}_com_regime"]["liquido"]
        ativo = total - series["referencia_com_regime"]["liquido"]
        for fonte, X in fontes.items():
            for amostra, idx in (("toda", indice), ("meses NEFIN", meses)):
                if fonte != "próprios" and amostra == "toda":
                    continue
                linhas.append({"carteira": config, "tipo": "total", "fonte": fonte, "amostra": amostra,
                               **regredir((total - cdi).loc[idx], X.loc[idx])})
                if config != "referencia":
                    linhas.append({"carteira": config, "tipo": "ativo", "fonte": fonte, "amostra": amostra,
                                   **regredir(ativo.loc[idx], X.loc[idx])})
    t = pd.DataFrame(linhas)
    t.to_csv(AQUI / "resultado.csv", index=False)

    # conferência: amostra toda com fatores próprios = Tabela de atribuição do texto (−0,27; t −2,38)
    comb = t.query("carteira == 'combined' and tipo == 'ativo' and fonte == 'próprios' and amostra == 'toda'").iloc[0]
    assert round(comb.b_const * 100, 2) == -0.27 and round(comb.t_const, 2) == -2.38, (comb.b_const, comb.t_const)

    # t de MQO (erro-padrão clássico) do alfa ativo líquido da Combined, fatores próprios
    y = series["combined_com_regime"]["liquido"] - series["referencia_com_regime"]["liquido"]
    dados = pd.concat([y.rename("y"), fontes["próprios"]], axis=1).dropna()
    mqo = sm.OLS(dados["y"], sm.add_constant(dados[CARHART])).fit()

    corr = pd.concat([fontes["próprios"].loc[meses].add_suffix(" próprio"), fontes["NEFIN"].loc[meses].add_suffix(" NEFIN")], axis=1).corr()

    v = lambda x, f="+.2f": format(x, f).replace(".", ",").replace("-", "−")  # noqa: E731
    cel = lambda r, k: f"{v(r[f'b_{k}'])} ({v(r[f't_{k}'])})"  # noqa: E731
    alfa = lambda r: f"{v(r['b_const'] * 100)} ({v(r['t_const'])})"  # noqa: E731
    p = lambda m: f"{m:%m/%Y}"  # noqa: E731
    md = ["# Atribuição com os fatores oficiais do NEFIN (c19)", "",
          "Gerado por `analises/atribuicao_nefin/rodar.py`. Carhart (Mkt-Rf, SMB, HML, WML), com regime, líquido de 20 bps por perna; "
          "excesso ao CDI; t de Newey-West com 3 defasagens; α em % ao mês. Fatores NEFIN: `nefin_factors_2026-12-03.csv` "
          "(baixado em 03/12/2026, diário até 08/09/2026). \"NEFIN (cópia local)\" = `data/raw/others/nefin_factors.csv`, versão "
          "anterior do mesmo arquivo (até 02/06/2026, a usada na Figura dos fatores): o NEFIN revisou as séries entre as duas versões, "
          "e com ela junho/2026 fica de fora (52 meses).", "",
          f"- Período com NEFIN: carteiras formadas de {p(meses.min())} a {p(meses.max())} (retornos de "
          f"{p(meses.min() + pd.DateOffset(months=1))} a {p(meses.max() + pd.DateOffset(months=1))}), {len(meses)} meses, "
          f"ou seja, a avaliação inteira ({len(indice)} meses).",
          f"- Correlação mensal próprio × NEFIN nesses meses: " +
          ", ".join(f"{k} {v(corr.loc[f'{k} próprio', f'{k} NEFIN'], '.2f')}" for k in CARHART) + ".", ""]
    for tipo, titulo in (("total", "## 1. Retorno total em excesso ao CDI"), ("ativo", "## 2. Retorno ativo contra o BL sem views")):
        md += [titulo, "", "| Carteira | Fatores | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² | Meses |", "|---|---|---|---|---|---|---|---|---|"]
        for _, r in t.query(f"tipo == '{tipo}' and amostra == 'meses NEFIN'").iterrows():
            md.append(f"| {NOMES[r.carteira]} | {r.fonte} | {alfa(r)} | {cel(r, 'Mkt-Rf')} | {cel(r, 'SMB')} | {cel(r, 'HML')} | "
                      f"{cel(r, 'WML')} | {v(r.r2, '.2f')} | {r.n} |")
        md.append("")
    md += ["## 3. t de MQO do alfa ativo líquido da Combined (fatores próprios, com regime)", "",
           f"α = {v(mqo.params['const'] * 100)}% a.m.; t de MQO (erro-padrão clássico) = {v(mqo.tvalues['const'])}; "
           f"t de Newey-West = {v(comb.t_const)}; {int(mqo.nobs)} meses.", ""]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return "\n".join(md)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        print(rodar())
