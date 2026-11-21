"""Testes de data_extraction/fatores.py. O banco real (Postgres) é trocado por
um sqlite em arquivo temporário com o mesmo schema mínimo (`fatores` +
`series_fatores`) -- o SQL do extrator é ANSI, roda igual nos dois."""

from __future__ import annotations

import sqlite3
from datetime import date

import pandas as pd
import pytest

from data_extraction import config, fatores


@pytest.fixture
def url_sqlite(tmp_path):
    caminho = tmp_path / "fatores.db"
    con = sqlite3.connect(caminho)
    con.executescript(
        """
        CREATE TABLE fatores (id INTEGER PRIMARY KEY, abreviacao TEXT, source TEXT);
        CREATE TABLE series_fatores (fator_id INTEGER, data DATE, retorno REAL);
        INSERT INTO fatores VALUES (1, 'WML', 'propria'), (2, 'WML_NEFIN', 'nefin');
        INSERT INTO series_fatores VALUES (1, '2020-01-02', 0.01), (2, '2020-01-02', 0.99);
        """
    )
    con.commit()
    con.close()
    return f"sqlite:///{caminho}"


def test_coletar_fatores_so_traz_propria(url_sqlite):
    df = fatores.coletar_fatores(url_sqlite)

    assert list(df.columns) == ["data", "fator", "retorno"]
    assert df["fator"].tolist() == ["WML"]
    assert df["retorno"].tolist() == [0.01]
    assert pd.api.types.is_datetime64_any_dtype(df["data"])


def test_extrair_pula_se_ja_existe(tmp_path, monkeypatch):
    destino = tmp_path / "fatores" / "fatores_2026-11-21.parquet"
    destino.parent.mkdir(parents=True)
    pd.DataFrame({"data": [], "fator": [], "retorno": []}).to_parquet(destino)
    monkeypatch.setattr(config, "DATA_RAW", tmp_path)
    monkeypatch.setattr(config, "DATABASE_URL", "qualquer")

    def nao_pode_chamar(url):
        raise AssertionError("não deveria consultar o banco de novo")

    monkeypatch.setattr(fatores, "coletar_fatores", nao_pode_chamar)

    assert fatores.extrair(date(2026, 11, 21)) == destino


def test_extrair_sem_database_url_erra(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_RAW", tmp_path)
    monkeypatch.setattr(config, "DATABASE_URL", None)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        fatores.extrair(date(2026, 11, 21))


def test_extrair_com_banco_vazio_erra_e_nao_salva(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_RAW", tmp_path)
    monkeypatch.setattr(config, "DATABASE_URL", "qualquer")
    monkeypatch.setattr(
        fatores, "coletar_fatores", lambda url: pd.DataFrame({"data": [], "fator": [], "retorno": []})
    )

    with pytest.raises(RuntimeError, match="nenhum fator"):
        fatores.extrair(date(2026, 11, 21))
    assert not (tmp_path / "fatores").exists()
