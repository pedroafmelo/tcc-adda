"""Conferência do export da Economatica (adda/conferencia.py). O "antigo" é o snapshot
real reduzido a 8 ativos; cada export "novo" é uma cópia modificada dele."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from adda import conferencia
from mega_brain import painel

TICKERS = {"PETR4", "VALE3", "ITUB4", "ABEV3", "WEGE3", "BBDC4", "MGLU3", "LREN3"}  # os do conftest


@pytest.fixture
def antigo(economatica_reduzida):
    return economatica_reduzida


@pytest.fixture(scope="module")
def universo(universo_reduzido_csv):
    from data_extraction import config as data_config

    ativos = data_config.carregar_universo(universo_reduzido_csv)
    assert {a.ticker for a in ativos} == TICKERS
    return ativos


def _novo(antigo, tmp_path, mudar=lambda nome, df: df):
    pasta = tmp_path / "novo"
    pasta.mkdir()
    for nome in conferencia.ARQUIVOS:
        mudar(nome, pd.read_parquet(antigo / f"{nome}.parquet")).to_parquet(pasta / f"{nome}.parquet", index=False)
    return pasta


def _reprovados(testes) -> list[str]:
    return [t.nome for t in testes if not t.aprovado]


def _numerico(coluna: pd.Series) -> pd.Series:
    return pd.to_numeric(coluna.replace("-", np.nan), errors="coerce")


def _escrever(coluna: pd.Series, valores: pd.Series) -> pd.Series:
    """Volta para o texto bruto do export ("-" onde não há valor)."""
    return valores.map(lambda v: "-" if pd.isna(v) else repr(float(v))).where(valores.notna(), coluna)


def test_export_identico_aprova(antigo, universo, tmp_path):
    testes = conferencia.conferir(antigo, _novo(antigo, tmp_path), universo)
    assert [t.nome for t in testes] == ["cabeçalho", "cobertura", "preço", "volume", "ibovespa", "composição", "fundamentos"]
    assert _reprovados(testes) == []


def test_preco_reajustado_por_provento_novo_aprova(antigo, universo, tmp_path):
    """Provento novo reajusta todo o histórico por uma constante: o retorno não muda."""
    def mudar(nome, df):
        if nome == "preco_volume":
            df.iloc[:, 2] = _escrever(df.iloc[:, 2], _numerico(df.iloc[:, 2]) * 0.97)
        return df

    assert _reprovados(conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)) == []


def test_ultimo_mes_do_snapshot_pode_mudar(antigo, universo, tmp_path):
    """O último mês do snapshot antigo pode ter sido exportado no meio do mês."""
    def mudar(nome, df):
        if nome == "preco_volume":
            julho = df.iloc[:, 1] == "Jul-2026"
            for i in (2, 4):
                df.loc[julho, df.columns[i]] = _escrever(df.loc[julho].iloc[:, i], _numerico(df.loc[julho].iloc[:, i]) * 1.5)
        if nome == "ibovespa":
            julho = df.iloc[:, 1].str.startswith("2026-07")
            df.loc[julho, df.columns[2]] = _escrever(df.loc[julho].iloc[:, 2], _numerico(df.loc[julho].iloc[:, 2]) * 1.1)
        return df

    assert _reprovados(conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)) == []


def test_colunas_em_outra_ordem_reprovam_no_cabecalho(antigo, universo, tmp_path):
    def mudar(nome, df):
        return df[[df.columns[0], df.columns[1], df.columns[4], df.columns[3], df.columns[2]]] if nome == "preco_volume" else df

    testes = conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)
    assert {"cabeçalho", "preço"} <= set(_reprovados(testes))
    assert any("preco_volume" in exemplo for exemplo in testes[0].exemplos)


def test_valores_trocados_com_cabecalho_certo_reprovam_no_preco(antigo, universo, tmp_path):
    def mudar(nome, df):
        if nome == "preco_volume":
            df.iloc[:, [2, 4]] = df.iloc[:, [4, 2]].to_numpy()
        return df

    testes = conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)
    assert "cabeçalho" not in _reprovados(testes) and "preço" in _reprovados(testes)
    preco = next(t for t in testes if t.nome == "preço")
    assert preco.exemplos and any(ticker in preco.exemplos[0] for ticker in TICKERS)


def test_ativo_faltando_reprova_na_cobertura(antigo, universo, tmp_path):
    def mudar(nome, df):
        return df[df.iloc[:, 0].map(painel._limpar_ticker) != "PETR4"] if nome == "preco_volume" else df

    testes = conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)
    assert "cobertura" in _reprovados(testes)
    assert any("PETR4" in exemplo for exemplo in next(t for t in testes if t.nome == "cobertura").exemplos)


def test_export_que_termina_antes_reprova_na_cobertura(antigo, universo, tmp_path):
    def mudar(nome, df):
        if nome == "preco_volume":
            df.loc[df.iloc[:, 1].isin(["Jun-2026", "Jul-2026"]), df.columns[2]] = "-"
        return df

    testes = conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)
    cobertura = next(t for t in testes if t.nome == "cobertura")
    assert not cobertura.aprovado and "05/2026" in cobertura.detalhe


def test_ativo_fora_do_indice_por_anos_reprova_na_composicao(antigo, universo, tmp_path):
    def mudar(nome, df):
        if nome == "composicao_ibov":
            anos = df.iloc[:, 1].str[-4:].isin(["2022", "2023", "2024", "2025"])
            df.loc[anos & (df.iloc[:, 0].map(painel._limpar_ticker) == "ITUB4"), df.columns[2]] = "-"
        return df

    assert _reprovados(conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)) == ["composição"]


def test_fundamentos_muito_diferentes_reprovam(antigo, universo, tmp_path):
    def mudar(nome, df):
        if nome == "fundamentos":
            linhas = np.arange(len(df)) % 5 == 0  # 20% dos balanços
            for i in painel._COLUNAS_FUNDAMENTOS:
                coluna = df.columns[i]
                df.loc[linhas, coluna] = _escrever(df.loc[linhas, coluna], _numerico(df.loc[linhas, coluna]) * 2)
        return df

    assert _reprovados(conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo)) == ["fundamentos"]


def test_relatorio_tem_tabela_e_exemplos(antigo, universo, tmp_path):
    def mudar(nome, df):
        if nome == "preco_volume":
            df.iloc[:, [2, 4]] = df.iloc[:, [4, 2]].to_numpy()
        return df

    texto = conferencia.relatorio(conferencia.conferir(antigo, _novo(antigo, tmp_path, mudar), universo))
    assert "| preço | reprovado |" in texto and "| cabeçalho | aprovado |" in texto and "antes" in texto
