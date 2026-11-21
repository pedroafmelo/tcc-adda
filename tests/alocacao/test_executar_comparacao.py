"""Testes de alocacao/executar_comparacao.py -- métricas de subperíodo."""

from __future__ import annotations

import pandas as pd
import pytest

from alocacao import executar_comparacao


def test_metricas_de_subperiodo_usam_turnover_da_serie_inteira():
    """O 1º mês do subperíodo tem giro (vem do mês anterior, fora do recorte):
    recortar os pesos antes perderia esse custo."""
    datas = pd.date_range("2024-11-01", periods=4, freq="MS")
    pesos = pd.DataFrame({"A": [1.0, 0.0, 0.0, 0.0], "B": [0.0, 1.0, 1.0, 1.0]}, index=datas)
    indice = pd.MultiIndex.from_product([["A", "B"], datas], names=["ativo", "data"])
    retorno = pd.Series(0.01, index=indice)
    cdi = pd.Series(0.0, index=datas)

    sub = executar_comparacao._metricas(pesos, retorno, cdi, inicio="2024-12-01")

    assert list(sub["retorno_mensal"]) == ["2024-12-01", "2025-01-01", "2025-02-01"]
    assert sub["turnover_medio"] == pytest.approx(1.0 / 3)  # giro total em dez, zero depois


def test_volatilidade_reportada_e_anualizada():
    datas = pd.date_range("2024-01-01", periods=4, freq="MS")
    pesos = pd.DataFrame({"A": [1.0] * 4}, index=datas)
    indice = pd.MultiIndex.from_product([["A"], datas], names=["ativo", "data"])
    retorno = pd.Series([0.01, -0.02, 0.03, 0.0], index=indice)

    m = executar_comparacao._metricas(pesos, retorno, pd.Series(0.0, index=datas))

    assert m["vol_anualizada"] == pytest.approx(retorno.std() * 12 ** 0.5)
