"""Defasagens de divulgação usadas no painel (Orleans #92): tabela das regras
(lidas das constantes de mega_brain/painel.py) + estatísticas reais da
divulgação dos balanços. Gera resultado.md. Uso (da raiz):
uv run python -m analises.defasagens.rodar"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from data_extraction import config
from mega_brain import painel as pm

AQUI = Path(__file__).resolve().parent


def estatisticas_balancos() -> dict:
    universo = {a.ticker for a in config.carregar_universo()}
    bruto = pd.read_parquet(pm.PASTA_ECONOMATICA / "fundamentos.parquet")
    colunas = bruto.columns
    bruto = bruto.rename(columns={colunas[pm._COL_ATIVO]: "ativo_bruto", colunas[pm._COL_DATA_BAL]: "data_bal",
                                  colunas[pm._COL_DTDVLG]: "data_divulgacao"})
    bruto = bruto[bruto["ativo_bruto"].map(pm._limpar_ticker).isin(universo)]
    for col in ("data_bal", "data_divulgacao"):
        bruto[col] = pd.to_datetime(bruto[col].replace("-", np.nan), errors="coerce")
    bruto = bruto.dropna(subset=["data_bal"])
    lag = (bruto["data_divulgacao"] - bruto["data_bal"]).dt.days
    suspeito = lag.isna() | (lag > pm.LAG_SUSPEITO_DIAS)
    validos = lag[~suspeito]
    return {"n": len(bruto), "validos": int((~suspeito).sum()), "contingencia": int(suspeito.sum()),
            "mediana": int(validos.median()), "p90": int(validos.quantile(0.9)), "maximo": int(validos.max())}


def rodar() -> str:
    e = estatisticas_balancos()
    pct = lambda k: f"{100 * e[k] / e['n']:.1f}".replace(".", ",")
    md = f"""# Defasagens de divulgação no painel

Convenção: a linha do mês M do painel usa o preço de fechamento de M e só informação
publicada até o fechamento de M; o alvo é o retorno de M para M+1. Regras em
`mega_brain/painel.py`.

| Dado | Frequência na fonte | Regra no painel | Por quê |
|---|---|---|---|
| IPCA, IGP-M | mensal | valor de referência M entra na linha M+{pm.LAG_MESES_IPCA_IGPM} | IBGE/FGV divulgam ~10–15 dias após o fim de M |
| Fundamentos (P/L, P/VPA, ROE, margem, DL/PL, receita, valor de mercado) | trimestral | último balanço com divulgação até o dia 1 do mês (merge_asof "para trás") | só usa balanço já público; balanço divulgado no meio do mês entra no mês seguinte (conservador) |
| Data de divulgação ausente ou implausível (> {pm.LAG_SUSPEITO_DIAS} dias) | — | fim do trimestre + {pm.LAG_FALLBACK_DIAS} dias | contingência; prazo legal de divulgação do ITR é 45 dias e do anual, 90 |
| CDI, Selic diária | diária | acumulada dentro de M | conhecida no fechamento de M |
| Selic meta, PTAX | diária | último valor de M | conhecida no fechamento de M |
| VIX | diária | último fechamento de M | conhecido no fechamento de M |
| Google Trends | mensal | valor de M na linha M | série mensal fecha junto com o mês (ver limitação da escala) |
| Composição do Ibovespa | quadrimestral (carteira teórica) | peso vigente em M | carteira divulgada antes da vigência |
| Fatores de risco próprios | diária | agregados dentro de M | conhecidos no fechamento de M |
| Retorno do Ibovespa no regime | mensal | retorno realizado de M−1 para M | evita usar o retorno futuro no SJM |

## Divulgação real dos balanços (universo de {len({a.ticker for a in config.carregar_universo()})} ações)

- Balanços: {e['n']}; com data de divulgação válida: {e['validos']} ({pct('validos')}%); pela contingência de {pm.LAG_FALLBACK_DIAS} dias: {e['contingencia']} ({pct('contingencia')}%).
- Defasagem entre o fim do trimestre e a divulgação: mediana de {e['mediana']} dias, percentil 90 de {e['p90']} dias, máximo de {e['maximo']} dias.
"""
    (AQUI / "resultado.md").write_text(md, encoding="utf-8")
    return md


if __name__ == "__main__":
    print(rodar())
