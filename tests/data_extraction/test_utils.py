from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from data_extraction import utils


def test_caminho_saida_formata_data(tmp_path: Path):
    p = utils.caminho_saida("trends", "trends", date(2026, 7, 5), base=tmp_path)
    assert p == tmp_path / "trends" / "trends_2026-07-05.parquet"


def test_salvar_e_saida_existe_parquet(tmp_path: Path):
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    destino = tmp_path / "vix" / "vix_2026-07-05.parquet"
    assert utils.saida_existe(destino) is None
    real = utils.salvar_dataframe(df, destino)
    assert real == destino
    assert utils.saida_existe(destino) == destino
    pd.testing.assert_frame_equal(pd.read_parquet(real), df)


def test_saida_existe_detecta_csv_irmao(tmp_path: Path):
    parquet = tmp_path / "macro" / "cdi_2026-07-05.parquet"
    csv = parquet.with_suffix(".csv")
    csv.parent.mkdir(parents=True)
    csv.write_text("serie,data,valor\n", encoding="utf-8")
    assert utils.saida_existe(parquet) == csv


def test_retry_reexecuta_ate_sucesso(monkeypatch):
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)
    chamadas = {"n": 0}

    @utils.retry_com_backoff((ValueError,), tentativas=3, delay_inicial=0.0, jitter=0.0)
    def instavel():
        chamadas["n"] += 1
        if chamadas["n"] < 3:
            raise ValueError("falha transitória")
        return "ok"

    assert instavel() == "ok"
    assert chamadas["n"] == 3


def test_retry_propaga_apos_esgotar(monkeypatch):
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)

    @utils.retry_com_backoff((ValueError,), tentativas=2, delay_inicial=0.0, jitter=0.0)
    def sempre_falha():
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        sempre_falha()


def test_ler_dataframe_le_parquet_e_csv(tmp_path: Path):
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    parquet = utils.salvar_dataframe(df, tmp_path / "p" / "x.parquet")
    pd.testing.assert_frame_equal(utils.ler_dataframe(parquet), df)
    csv = tmp_path / "c" / "y.csv"
    csv.parent.mkdir(parents=True)
    df.to_csv(csv, index=False)
    pd.testing.assert_frame_equal(utils.ler_dataframe(csv), df)
