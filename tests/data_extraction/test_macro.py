import pandas as pd

from data_extraction import macro


def test_sgs_para_longo():
    idx = pd.to_datetime(["2010-01-01", "2010-02-01"])
    df = pd.DataFrame({"cdi": [0.5, 0.6]}, index=idx)
    df.index.name = "Date"
    longo = macro.sgs_para_longo("cdi", df)
    assert list(longo.columns) == ["serie", "data", "valor"]
    assert longo["serie"].unique().tolist() == ["cdi"]
    assert longo["valor"].tolist() == [0.5, 0.6]
    assert longo["data"].tolist() == list(idx)


def test_coletar_sgs_usa_sgs_get(monkeypatch):
    chamado = {}

    def fake_get(codigos, start=None, end=None):
        chamado["codigos"] = codigos
        idx = pd.to_datetime([start])
        return pd.DataFrame({list(codigos)[0]: [1.0]}, index=idx)

    monkeypatch.setattr(macro.sgs, "get", fake_get)
    out = macro.coletar_sgs({"cdi": 12}, "2010-01-01", "2010-02-01")
    assert chamado["codigos"] == {"cdi": 12}
    assert "cdi" in out


def test_janelas_respeita_limite_10_anos():
    js = macro._janelas("2010-01-01", "2026-07-07", anos=9)
    assert len(js) == 2  # 16 anos -> 2 janelas de <=9 anos
    assert js[0][0] == "2010-01-01"
    assert js[-1][1] == "2026-07-07"


def test_coletar_sgs_fatia_janela_longa(monkeypatch):
    chamadas = []

    def fake_get(codigos, start=None, end=None):
        chamadas.append((start, end))
        idx = pd.to_datetime([start])
        return pd.DataFrame({list(codigos)[0]: [1.0]}, index=idx)

    monkeypatch.setattr(macro.sgs, "get", fake_get)
    macro.coletar_sgs({"cdi": 12}, "2010-01-01", "2026-07-07")
    assert len(chamadas) >= 2  # janela > 10 anos foi fatiada


def test_coletar_ptax_normaliza_multicoluna(monkeypatch):
    idx = pd.to_datetime(["2010-01-04", "2010-01-05"])
    frame = pd.DataFrame(
        {"cotacaoCompra": [1.70, 1.71], "cotacaoVenda": [1.72, 1.73]}, index=idx
    )
    frame.index.name = "Date"
    monkeypatch.setattr(macro.currency, "get", lambda *a, **k: frame)
    longo = macro.coletar_ptax("2010-01-01", "2010-02-01")
    assert list(longo.columns) == ["serie", "data", "valor"]
    assert longo["serie"].unique().tolist() == ["usd_brl_ptax"]
    assert longo["valor"].tolist() == [1.72, 1.73]  # usa a coluna de venda
