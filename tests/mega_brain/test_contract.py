"""Testes do contrato de interface da feature (mega_brain/contract.py)."""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest

from mega_brain import contract


def _painel_sintetico() -> pd.DataFrame:
    ativos = ["PETR4", "VALE3", "ITUB4"]
    datas = pd.date_range("2020-01-31", periods=4, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    return pd.DataFrame(
        {
            "preco": np.arange(len(index), dtype=float),
            "trends_empresa": np.arange(len(index), dtype=float) * 2,
        },
        index=index,
    )


def test_candidate_metadata_guarda_campos_e_e_imutavel():
    meta = contract.CandidateMetadata(
        code="def compute_feature(panel):\n    return panel['preco']",
        justificativa="Momentum de preço de curto prazo.",
        rota="structured",
    )
    assert meta.code.startswith("def compute_feature")
    assert meta.justificativa == "Momentum de preço de curto prazo."
    assert meta.rota == "structured"

    with pytest.raises(dataclasses.FrozenInstanceError):
        meta.rota = "dspy"


def test_normalizar_cross_sectional_bate_com_zscore_manual():
    panel = _painel_sintetico()
    raw = panel["preco"]
    resultado = contract.normalizar_cross_sectional(raw)

    primeira_data = panel.index.get_level_values("data")[0]
    fatia_raw = raw.xs(primeira_data, level="data")
    esperado = (fatia_raw - fatia_raw.mean()) / fatia_raw.std()

    pd.testing.assert_series_equal(
        resultado.xs(primeira_data, level="data"), esperado, check_names=False
    )


def test_normalizar_cross_sectional_com_desvio_zero_gera_nan_sem_inf():
    ativos = ["PETR4", "VALE3", "ITUB4"]
    datas = pd.date_range("2020-01-31", periods=2, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    raw = pd.Series(5.0, index=index)  # mesmo valor bruto pra todo mundo, toda data

    resultado = contract.normalizar_cross_sectional(raw)

    assert resultado.isna().all()
    assert not np.isinf(resultado.dropna()).any()


def test_validar_formato_saida_aceita_indice_correto():
    panel = _painel_sintetico()
    resultado = panel["preco"].copy()

    contract.validar_formato_saida(resultado, panel)  # não deve lançar


def test_validar_formato_saida_rejeita_indice_incompleto():
    panel = _painel_sintetico()
    resultado = panel["preco"].iloc[:-1]  # falta a última linha

    with pytest.raises(ValueError, match="índice"):
        contract.validar_formato_saida(resultado, panel)


def test_validar_formato_saida_rejeita_dataframe_em_vez_de_series():
    panel = _painel_sintetico()
    resultado = panel[["preco"]]  # DataFrame, não Series

    with pytest.raises(ValueError, match="Series"):
        contract.validar_formato_saida(resultado, panel)


def test_normalizar_usa_regua_dos_elegiveis():
    """Média/desvio do mês vêm só dos elegíveis (membros do índice), mas a
    régua é aplicada a todas as linhas com dado -- o não-membro fica com
    valor (serve de histórico pro LSTM/GRU), não NaN."""
    indice = pd.MultiIndex.from_product([["A", "B", "C", "D"], [pd.Timestamp("2020-01-01")]], names=["ativo", "data"])
    raw = pd.Series([1.0, 2.0, 3.0, 10.0], index=indice)
    elegivel = pd.Series([True, True, True, False], index=indice)

    normalizado = contract.normalizar_cross_sectional(raw, elegivel)

    assert normalizado.tolist() == pytest.approx([-1.0, 0.0, 1.0, 8.0])


def test_elegibilidade_e_peso_ibov_nao_nulo():
    indice = pd.MultiIndex.from_product([["A", "B"], [pd.Timestamp("2020-01-01")]], names=["ativo", "data"])
    panel = pd.DataFrame({"peso_ibov": [1.5, float("nan")]}, index=indice)
    assert contract.elegibilidade(panel).tolist() == [True, False]
