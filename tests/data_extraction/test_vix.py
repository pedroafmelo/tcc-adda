import pandas as pd

from data_extraction import vix


def test_coletar_vix_renomeia_colunas(monkeypatch):
    idx = pd.to_datetime(["1990-01-02", "1990-01-03"])
    bruto = pd.DataFrame(
        {"Open": [17.2, 18.0], "High": [18.0, 19.0], "Low": [17.0, 17.5],
         "Close": [17.5, 18.5], "Adj Close": [17.5, 18.5], "Volume": [0, 0]},
        index=idx,
    )
    bruto.index.name = "Date"
    monkeypatch.setattr(vix.yf, "download", lambda *a, **k: bruto)
    df = vix.coletar_vix("^VIX")
    assert list(df.columns) == ["data", "open", "high", "low", "close"]
    assert df["close"].tolist() == [17.5, 18.5]
    assert df["data"].tolist() == list(idx)


def test_coletar_vix_lida_com_multiindex(monkeypatch):
    idx = pd.to_datetime(["1990-01-02"])
    cols = pd.MultiIndex.from_product([["Open", "High", "Low", "Close"], ["^VIX"]])
    bruto = pd.DataFrame([[17.2, 18.0, 17.0, 17.5]], index=idx, columns=cols)
    bruto.index.name = "Date"
    monkeypatch.setattr(vix.yf, "download", lambda *a, **k: bruto)
    df = vix.coletar_vix("^VIX")
    assert list(df.columns) == ["data", "open", "high", "low", "close"]
    assert df["open"].iloc[0] == 17.2
