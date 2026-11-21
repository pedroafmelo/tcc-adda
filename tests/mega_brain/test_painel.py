"""Testes da lógica pura de mega_brain/painel.py — sem depender dos arquivos
reais em data/raw (esses são conferidos manualmente, não em CI/pytest, porque
são dados grandes e específicos do ambiente local).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mega_brain import painel


def test_slug_remove_acento_e_espaco():
    assert painel._slug("inflação") == "inflacao"
    assert painel._slug("dólar") == "dolar"
    assert painel._slug("Selic Meta") == "selic_meta"


def test_mes_inicio_normaliza_pro_dia_1():
    datas = pd.to_datetime(["2020-03-15", "2020-03-31", "2020-04-01"])
    resultado = pd.DatetimeIndex(painel._mes_inicio(datas))
    assert list(resultado.day) == [1, 1, 1]
    assert list(resultado.month) == [3, 3, 4]


def test_limpar_ticker_remove_sufixo_de_bolsa():
    assert painel._limpar_ticker("PETR4<XBSP>") == "PETR4"
    assert painel._limpar_ticker("ITUB4") == "ITUB4"


def test_acumular_taxa_diaria_bate_com_composicao_manual():
    # 3 dias de 1% ao dia: (1.01)^3 - 1 = 3,0301%, não 3% (soma) nem 1% (último)
    valores = pd.Series([1.0, 1.0, 1.0])
    resultado = painel._acumular_taxa_diaria(valores)
    esperado = ((1.01**3) - 1) * 100
    assert resultado == pytest.approx(esperado)


def test_acumular_taxa_diaria_taxa_zero_nao_muda_nada():
    valores = pd.Series([0.0, 0.0, 0.0])
    assert painel._acumular_taxa_diaria(valores) == pytest.approx(0.0)


def test_defasar_meses_desloca_indice_sem_mudar_valores():
    # regressao Etapa 5: IPCA/IGP-M só divulgados ~1 mês depois do fim do
    # mês de referência -- valor de janeiro só "passa a valer" em fevereiro
    indice = pd.DatetimeIndex(["2020-01-01", "2020-02-01", "2020-03-01"])
    serie = pd.Series([1.0, 2.0, 3.0], index=indice)

    defasada = painel._defasar_meses(serie, meses=1)

    assert list(defasada.index) == list(pd.DatetimeIndex(["2020-02-01", "2020-03-01", "2020-04-01"]))
    assert list(defasada.values) == [1.0, 2.0, 3.0]


def test_defasar_meses_com_zero_nao_muda_nada():
    indice = pd.DatetimeIndex(["2020-01-01", "2020-02-01"])
    serie = pd.Series([1.0, 2.0], index=indice)

    defasada = painel._defasar_meses(serie, meses=0)

    assert defasada.index.equals(serie.index)


def test_meses_pt_cobre_os_12_meses():
    assert len(painel.MESES_PT) == 12
    assert painel.MESES_PT["Jan"] == "01"
    assert painel.MESES_PT["Dez"] == "12"


def test_filtrar_janela_recorta_so_o_intervalo():
    ativos = ["A", "B"]
    datas = pd.date_range("2018-06-30", periods=48, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    serie = pd.Series(range(len(index)), index=index, dtype=float)

    recortada = painel.filtrar_janela(serie, *painel.JANELA_DESCOBERTA)

    datas_recortadas = recortada.index.get_level_values("data")
    assert datas_recortadas.min() >= pd.Timestamp("2019-01-01")
    assert datas_recortadas.max() <= pd.Timestamp("2021-12-31")
    assert len(recortada) < len(serie)


def test_carregar_trends_liga_empresa_a_todos_os_tickers(tmp_path):
    """Regressão: o termo de empresa é coletado uma vez só (dedup por nome) e
    gravado com o ticker de quem o coletou primeiro -- PETR4, BBDC4, VALE5 e
    os tickers antigos (AMBV4...) ficavam sem trends_empresa."""
    from data_extraction.config import Ativo

    bruto = pd.DataFrame(
        {
            "termo": ["Petrobras", "PETR3", "PETR4"],
            "categoria": ["empresa", "ticker", "ticker"],
            "ticker_ativo": ["PETR3", "PETR3", "PETR4"],
            "data": pd.to_datetime(["2020-01-01"] * 3),
            "valor": [50.0, 10.0, 20.0],
        }
    )
    caminho = tmp_path / "trends_2026-11-21.parquet"
    bruto.to_parquet(caminho)
    universo = [Ativo("PETR3", "Petrobras", ""), Ativo("PETR4", "Petrobras", "")]

    por_ativo, _ = painel.carregar_trends(universo, caminho)

    assert por_ativo.loc[("PETR4", pd.Timestamp("2020-01-01")), "trends_empresa"] == 50.0
    assert por_ativo.loc[("PETR3", pd.Timestamp("2020-01-01")), "trends_empresa"] == 50.0
    assert por_ativo.loc[("PETR4", pd.Timestamp("2020-01-01")), "trends_ticker"] == 20.0
