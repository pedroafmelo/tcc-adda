"""Testes de regime/dados.py. `extrair_serie_mercado` sempre lê os arquivos
reais de fatores próprios/Ibovespa (não são mockados, mesma convenção de
mega_brain/painel.py -- os loaders de arquivo não são isolados de I/O), mas
o painel de entrada é sintético e pequeno, num intervalo de datas onde já
confirmamos manualmente que os arquivos reais têm cobertura (2019)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mega_brain import painel as painel_mod
from regime import dados


def _painel_sintetico(n_ativos=3, inicio="2019-01-01", n_meses=12) -> pd.DataFrame:
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range(inicio, periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    # valores broadcast (mesmo valor pra todo ativo no mês), como no painel real
    painel = pd.DataFrame(index=index)
    for col in dados.COLUNAS_PAINEL:
        valores_por_data = pd.Series(rng.uniform(1, 10, n_meses), index=datas)
        painel[col] = painel.index.get_level_values("data").map(valores_por_data)
    return painel


def test_extrair_serie_mercado_tem_as_8_colunas_esperadas():
    serie = dados.extrair_serie_mercado(_painel_sintetico())
    esperado = {
        "vix",
        "ipca",
        "delta_cdi",
        "retorno_usd_brl",
        "delta_trends_crise",
        "retorno_ibovespa",
        "vol_mercado",
        "wml",
    }
    assert set(serie.columns) == esperado


def test_extrair_serie_mercado_sem_nulos_no_meio_da_serie():
    serie = dados.extrair_serie_mercado(_painel_sintetico())
    # a 1a e a ultima linha podem cair fora por causa do diff/pct_change ou
    # de borda de cobertura -- o meio da serie não pode ter nulo
    assert not serie.iloc[2:-2].isna().any().any()


def test_retorno_ibovespa_e_o_retorno_realizado_nao_o_futuro():
    """Regressão do bug de look-ahead: `carregar_ibovespa()` guarda em `t` o
    retorno de t->t+1 (convenção usada como alvo na Etapa 3); aqui
    queremos o retorno já realizado até `t` (de t-1->t), ou seja, a mesma
    série deslocada +1 mês."""
    serie = dados.extrair_serie_mercado(_painel_sintetico())
    retorno_futuro_bruto = painel_mod.carregar_ibovespa()

    for data in serie.index[2:-2]:
        mes_anterior = data - pd.DateOffset(months=1)
        esperado = retorno_futuro_bruto.loc[mes_anterior]
        assert serie.loc[data, "retorno_ibovespa"] == pytest.approx(esperado)


def test_cdi_e_ptax_e_trends_crise_entram_como_variacao_nao_nivel():
    """Regressão do achado de tendência secular (.claude/etapa_4_status.md):
    usar o nível bruto de cdi/usd_brl_ptax/trends_macro_crise faz o SJM
    aprender só a quebra estrutural, não os ciclos de regime -- por isso
    essas 3 colunas não podem aparecer como nível no resultado final."""
    serie = dados.extrair_serie_mercado(_painel_sintetico())
    assert "cdi" not in serie.columns
    assert "usd_brl_ptax" not in serie.columns
    assert "trends_macro_crise" not in serie.columns


def test_calcular_dispersao_ibov_ignora_nao_membros():
    ativos = ["A0", "A1", "A2"]
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame(index=index)
    # A2 nunca é membro -- retorno dele não pode entrar na dispersão
    panel["preco"] = [100, 110, 121, 100, 90, 81, 100, 1000, 1]
    panel["peso_ibov"] = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, np.nan, np.nan, np.nan]

    dispersao = dados.calcular_dispersao_ibov(panel)

    # em 2020-02, A0 sobe 10% e A1 cai 10% -- dispersao > 0 só entre A0/A1
    retorno_a0 = 0.10
    retorno_a1 = -0.10
    esperado = pd.Series([retorno_a0, retorno_a1]).std()
    assert dispersao.loc["2020-02-01"] == pytest.approx(esperado)


def test_calcular_volatilidade_movel_e_o_desvio_padrao_na_janela():
    serie = pd.Series([1.0, 2.0, 3.0, 10.0, 11.0, 12.0], index=pd.date_range("2020-01-01", periods=6, freq="MS"))
    vol = dados.calcular_volatilidade_movel(serie, janela=3)

    assert vol.iloc[:2].isna().all()  # sem 3 meses ainda, nao da pra calcular
    assert vol.iloc[2] == pytest.approx(serie.iloc[0:3].std())
    assert vol.iloc[-1] == pytest.approx(serie.iloc[-3:].std())
    assert vol.name == f"vol_movel_{serie.name}"


def test_carregar_fatores_agrega_por_mes(tmp_path):
    """vol_mercado = desvio-padrão dos retornos diários de Mkt-Rf no mês;
    wml = retorno composto do WML no mês."""
    dias = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06"])
    longo = pd.concat(
        [
            pd.DataFrame({"data": dias, "fator": "Mkt-Rf", "retorno": [0.01, -0.01, 0.02]}),
            pd.DataFrame({"data": dias, "fator": "WML", "retorno": [0.1, 0.1, -0.5]}),
            pd.DataFrame({"data": dias, "fator": "SMB", "retorno": [9.0, 9.0, 9.0]}),
        ]
    )
    caminho = tmp_path / "fatores_2026-11-21.parquet"
    longo.to_parquet(caminho)

    resultado = dados._carregar_fatores(caminho)

    assert list(resultado.columns) == ["vol_mercado", "wml"]
    assert resultado.index.tolist() == [pd.Timestamp("2020-01-01")]
    assert resultado.loc["2020-01-01", "vol_mercado"] == pytest.approx(pd.Series([0.01, -0.01, 0.02]).std())
    assert resultado.loc["2020-01-01", "wml"] == pytest.approx(1.1 * 1.1 * 0.5 - 1)


def test_extrair_serie_mercado_pode_excluir_a_atencao_a_crise():
    """Ablação do regime: sem a variação da busca por "crise", as outras 7
    variáveis continuam iguais."""
    completa = dados.extrair_serie_mercado(_painel_sintetico())
    sem_crise = dados.extrair_serie_mercado(_painel_sintetico(), excluir=["delta_trends_crise"])

    assert "delta_trends_crise" not in sem_crise.columns
    pd.testing.assert_frame_equal(sem_crise, completa.drop(columns="delta_trends_crise"))
