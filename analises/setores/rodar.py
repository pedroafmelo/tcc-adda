"""Exposição setorial média da configuração oficial (v7) (2026-11-26).

Peso médio por subsetor (classificação `termo_setorial` do universo, a mesma do relatório mensal)
nos 53 meses da avaliação: BL Combined e BL sem views (com regime, pesos do backtest oficial),
Ibovespa (pesos do índice renormalizados entre os ativos investíveis do mês, o benchmark do BL e do
relatório) e pesos iguais. Média simples dos meses; mês sem peso no setor conta como zero.

Conferências: em cada mês cada carteira soma 100%; os acumulados das carteiras batem com o
backtest oficial (`analises.carteiras.rodar.series_de_pesos`). Saída: tabelas/setores_medios.{md,tex}.
Uso (da raiz): uv run python -m analises.setores.rodar"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from adda import backtest, configuracao
from alocacao import covariancia
from analises.carteiras.rodar import series_de_pesos
from data_extraction import config as data_config
from relatorio import tabelas

AQUI = Path(__file__).resolve().parent
OFICIAL = AQUI.parent.parent / "alocacao" / "resultados" / "versoes" / "v7_rede_calibrada" / "comparacao_run_backtest.json"


def _por_setor(pesos: pd.DataFrame, setor: dict[str, str]) -> pd.DataFrame:
    """data x setor, cada linha somando 1."""
    largo = pesos.T.groupby([setor.get(t, "sem setor") for t in pesos.columns]).sum().T
    assert np.allclose(largo.sum(axis=1), 1.0, atol=1e-6), "carteira não soma 100% em algum mês"
    return largo


def rodar() -> pd.DataFrame:
    cfg = configuracao.carregar()
    ctx = backtest.preparar(cfg)
    resultado = backtest.rodar(cfg, ctx)
    doc = json.loads(OFICIAL.read_text(encoding="utf-8"))
    pesos = {
        "BL Combined": resultado["_pesos"]["bl"]["combined_com_regime"],
        "BL sem views": resultado["_pesos"]["bl_sem_views"]["combined_com_regime"],
        "Pesos iguais": resultado["_pesos"]["equal_weighted"]["equal_weighted"],
    }
    oficiais = {"BL Combined": doc["estrategias"]["combined_com_regime"], "BL sem views": doc["estrategias"]["structured_com_regime"],
                "Pesos iguais": doc["equal_weighted"]}
    for nome, w in pesos.items():
        _, liquido, _ = series_de_pesos(w, ctx.retorno_futuro, cfg.alocacao.custo_por_perna)
        assert abs((1 + liquido).prod() - 1 - oficiais[nome]["acumulado_liquido"]) < 1e-12, nome

    retorno = covariancia.retorno_realizado(ctx.panel, cfg.alocacao.volume_minimo)
    minimo = cfg.alocacao.historico_minimo_meses
    pesos["Ibovespa"] = pd.DataFrame({d: covariancia.pesos_mercado(ctx.panel, d, retorno, minimo) for d in ctx.datas}).T.fillna(0.0)

    setor = {a.ticker: a.termo_setorial for a in data_config.carregar_universo()}
    medias = pd.DataFrame({nome: _por_setor(w, setor).reindex(ctx.datas).mean() for nome, w in pesos.items()}).fillna(0.0)
    medias = medias[["BL Combined", "BL sem views", "Ibovespa", "Pesos iguais"]].sort_values("Ibovespa", ascending=False)
    assert np.allclose(medias.sum(), 1.0, atol=1e-6)
    medias.to_csv(AQUI / "setores_medios.csv")

    linhas = [[s] + [tabelas.num(100 * v, 1, sinal=False) + "%" for v in linha] for s, linha in medias.iterrows()]
    tabelas.escrever("setores_medios", ["Subsetor", *medias.columns], linhas, AQUI / "tabelas")
    return medias


if __name__ == "__main__":
    medias = rodar()
    print((AQUI / "tabelas" / "setores_medios.md").read_text())
    print("sem setor:", medias.loc["sem setor"].to_dict() if "sem setor" in medias.index else "nenhum")
