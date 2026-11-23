"""Testes de data_extraction/fatores.py. O endpoint real é trocado por uma resposta
falsa do `requests.get` com o mesmo layout (data + uma coluna por fator)."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest

from data_extraction import config, fatores


def _servir(monkeypatch, colunas=fatores.FATORES) -> list[dict]:
    """Faz o `requests.get` devolver um CSV pequeno; devolve os kwargs de cada chamada."""
    linhas = {"data": ["2020-01-03", "2020-01-02"]} | {f: [0.02, 0.01] for f in colunas}
    texto = pd.DataFrame(linhas).to_csv(index=False)
    chamadas = []

    def get(url, **kwargs):
        chamadas.append(kwargs)
        return SimpleNamespace(text=texto, raise_for_status=lambda: None)

    monkeypatch.setattr(fatores.requests, "get", get)
    return chamadas


def test_coletar_fatores_vira_formato_longo_ordenado(monkeypatch):
    _servir(monkeypatch)
    df = fatores.coletar_fatores("https://exemplo/fatores")

    assert list(df.columns) == ["data", "fator", "retorno"]
    assert len(df) == 2 * len(fatores.FATORES)
    assert df["data"].is_monotonic_increasing
    assert df["fator"].head(6).tolist() == sorted(fatores.FATORES)
    assert df["retorno"].head(6).tolist() == [0.01] * 6  # 2020-01-02 vem primeiro
    assert pd.api.types.is_datetime64_any_dtype(df["data"])


def test_download_tem_tempo_limite(monkeypatch):
    """Sem timeout, um servidor que aceita a conexão e trava deixa o update-data pendurado."""
    chamadas = _servir(monkeypatch)
    fatores.coletar_fatores("https://exemplo/fatores")
    assert chamadas[0].get("timeout")


def test_coletar_fatores_recusa_csv_sem_algum_fator(monkeypatch):
    _servir(monkeypatch, colunas=("BAB", "HML", "IML", "Mkt-Rf", "SMB"))
    with pytest.raises(RuntimeError, match="WML"):
        fatores.coletar_fatores("https://exemplo/fatores")


def test_extrair_pula_se_ja_existe(tmp_path, monkeypatch):
    destino = tmp_path / "fatores" / "fatores_2026-11-21.parquet"
    destino.parent.mkdir(parents=True)
    pd.DataFrame({"data": [], "fator": [], "retorno": []}).to_parquet(destino)
    monkeypatch.setattr(config, "DATA_RAW", tmp_path)

    def nao_pode_chamar(url):
        raise AssertionError("não deveria baixar de novo")

    monkeypatch.setattr(fatores, "coletar_fatores", nao_pode_chamar)

    assert fatores.extrair(date(2026, 11, 21)) == destino


def test_extrair_com_resposta_vazia_erra_e_nao_salva(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_RAW", tmp_path)
    monkeypatch.setattr(
        fatores, "coletar_fatores", lambda url: pd.DataFrame({"data": [], "fator": [], "retorno": []})
    )

    with pytest.raises(RuntimeError, match="nenhum fator"):
        fatores.extrair(date(2026, 11, 21))
    assert not (tmp_path / "fatores").exists()
