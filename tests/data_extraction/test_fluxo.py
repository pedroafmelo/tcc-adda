import pandas as pd
import pytest

from data_extraction import config, fluxo, utils


class FakeResp:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or []

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_investidores_para_longo_mapeia_categorias():
    registros = [
        {"date": "2010-01-04", "foreigners": 100.0, "institutional": -50.0,
         "individuals": 10.0, "financial_institutions": 5.0, "other": 1.0,
         "companies": 2.0, "clubs": 3.0},
    ]
    df = fluxo.investidores_para_longo(registros)
    assert list(df.columns) == ["categoria_investidor", "data", "saldo_financeiro", "tipo_mercado"]
    est = df[df["categoria_investidor"] == "estrangeiro"]
    assert est["saldo_financeiro"].iloc[0] == 100.0
    assert est["tipo_mercado"].isna().all()
    assert set(df["categoria_investidor"]) == set(config.INVESTOR_FIELD_MAP.values())
    assert df["data"].iloc[0] == pd.Timestamp("2010-01-04")


def test_buscar_investidores_401_gera_erro_auth(monkeypatch):
    monkeypatch.setattr(fluxo.requests, "get", lambda *a, **k: FakeResp(401))
    with pytest.raises(utils.ErroAutenticacao, match="DADOSDEMERCADO_API_TOKEN"):
        fluxo.buscar_investidores("token_ruim")


def test_buscar_investidores_429_gera_rate_limit(monkeypatch):
    # desabilita sleep para o retry não demorar; 429 sempre -> ErroRateLimit ao esgotar
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)
    monkeypatch.setattr(fluxo.requests, "get", lambda *a, **k: FakeResp(429))
    with pytest.raises(utils.ErroRateLimit):
        fluxo.buscar_investidores("token_ok")


def test_buscar_investidores_sucesso(monkeypatch):
    payload = [{"date": "2010-01-04", "foreigners": 1.0}]
    monkeypatch.setattr(fluxo.requests, "get", lambda *a, **k: FakeResp(200, payload))
    assert fluxo.buscar_investidores("token_ok") == payload
