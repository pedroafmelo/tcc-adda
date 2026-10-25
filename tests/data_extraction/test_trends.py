from datetime import date

import pandas as pd
import pytest
import requests

from data_extraction import config, trends, utils


def test_construir_keywords_gera_3_por_ativo_mais_macro():
    universo = [config.Ativo("PETR4", "Petrobras", "petróleo")]
    kws = trends.construir_keywords(universo, ["Selic", "juros"])
    assert kws[:3] == [
        {"termo": "Petrobras", "categoria": "empresa", "ticker_ativo": "PETR4"},
        {"termo": "PETR4", "categoria": "ticker", "ticker_ativo": "PETR4"},
        # setor é compartilhado entre ativos -> ticker_ativo None (dedup)
        {"termo": "petróleo", "categoria": "setor", "ticker_ativo": None},
    ]
    assert kws[3] == {"termo": "Selic", "categoria": "macro", "ticker_ativo": None}


def test_agrupar_em_lotes_respeita_limite():
    itens = list(range(12))
    lotes = trends.agrupar_em_lotes(itens, tamanho=5)
    assert [len(l) for l in lotes] == [5, 5, 2]


def test_para_formato_longo():
    idx = pd.to_datetime(["2021-01-03", "2021-01-10"])
    df_wide = pd.DataFrame(
        {"Petrobras": [50, 60], "Selic": [10, 20], "isPartial": [False, False]},
        index=idx,
    )
    df_wide.index.name = "date"
    meta = [
        {"termo": "Petrobras", "categoria": "empresa", "ticker_ativo": "PETR4"},
        {"termo": "Selic", "categoria": "macro", "ticker_ativo": None},
    ]
    longo = trends.para_formato_longo(df_wide, meta)
    assert list(longo.columns) == ["termo", "categoria", "ticker_ativo", "data", "valor"]
    assert "isPartial" not in longo["termo"].values
    petr = longo[(longo["termo"] == "Petrobras") & (longo["data"] == pd.Timestamp("2021-01-10"))]
    assert petr["valor"].iloc[0] == 60
    assert petr["categoria"].iloc[0] == "empresa"
    assert petr["ticker_ativo"].iloc[0] == "PETR4"


def test_construir_keywords_filtra_categorias():
    universo = [config.Ativo("PETR4", "Petrobras", "petróleo")]
    kws = trends.construir_keywords(universo, ["Selic"], categorias=("empresa", "macro"))
    assert kws == [
        {"termo": "Petrobras", "categoria": "empresa", "ticker_ativo": "PETR4"},
        {"termo": "Selic", "categoria": "macro", "ticker_ativo": None},
    ]


def test_construir_keywords_deduplica_setor():
    universo = [
        config.Ativo("ITUB4", "Itaú", "banco"),
        config.Ativo("BBDC4", "Bradesco", "banco"),
    ]
    kws = trends.construir_keywords(universo, [], categorias=("setor",))
    # "banco" aparece uma vez só, apesar de dois bancos
    assert kws == [{"termo": "banco", "categoria": "setor", "ticker_ativo": None}]


def _fixture_serpapi():
    """Resposta mínima do engine google_trends (TIMESERIES) do SerpApi."""
    return {
        "interest_over_time": {
            "timeline_data": [
                {"date": "Jan 2015", "timestamp": "1420070400",
                 "values": [{"query": "Petrobras", "value": "50", "extracted_value": 50}]},
                {"date": "Feb 2015", "timestamp": "1422748800",
                 "values": [{"query": "Petrobras", "value": "75", "extracted_value": 75}]},
            ]
        }
    }


class _FakeResp:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_serpapi_para_wide():
    df = trends._serpapi_para_wide(_fixture_serpapi(), "Petrobras")
    assert list(df.columns) == ["Petrobras"]
    assert df["Petrobras"].tolist() == [50, 75]
    assert df.index[0] == pd.Timestamp("2015-01-01")


def test_serpapi_para_wide_vazio():
    df = trends._serpapi_para_wide({"interest_over_time": {"timeline_data": []}}, "Nada")
    assert df.empty


def test_serpapi_para_wide_ignora_partial():
    resp = {
        "interest_over_time": {
            "timeline_data": [
                {"timestamp": "1420070400", "values": [{"extracted_value": 50}]},
                {"timestamp": "1422748800", "partial_data": True,
                 "values": [{"extracted_value": 99}]},
            ]
        }
    }
    df = trends._serpapi_para_wide(resp, "X")
    assert df["X"].tolist() == [50]  # ponto parcial (mês incompleto) descartado


def test_serpapi_provider_sucesso(monkeypatch):
    prov = trends.SerpApiProvider("chave")
    monkeypatch.setattr(trends.requests, "get", lambda *a, **k: _FakeResp(200, _fixture_serpapi()))
    df = prov.coletar_lote(["Petrobras"])
    assert df["Petrobras"].tolist() == [50, 75]


def test_serpapi_provider_401_erro_auth(monkeypatch):
    prov = trends.SerpApiProvider("chave_ruim")
    monkeypatch.setattr(trends.requests, "get", lambda *a, **k: _FakeResp(401))
    with pytest.raises(utils.ErroAutenticacao, match="SERPAPI_KEY"):
        prov.coletar_lote(["Petrobras"])


def test_serpapi_provider_429_rate_limit(monkeypatch):
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)
    prov = trends.SerpApiProvider("chave")
    monkeypatch.setattr(trends.requests, "get", lambda *a, **k: _FakeResp(429))
    with pytest.raises(utils.ErroRateLimit):
        prov.coletar_lote(["Petrobras"])


def test_serpapi_provider_400_pula_termo(monkeypatch):
    prov = trends.SerpApiProvider("chave")
    monkeypatch.setattr(trends.requests, "get", lambda *a, **k: _FakeResp(400))
    df = prov.coletar_lote(["-"])
    assert df.empty  # termo inválido -> pula (não crasha)


def test_serpapi_provider_5xx_transitorio(monkeypatch):
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)
    prov = trends.SerpApiProvider("chave")
    monkeypatch.setattr(trends.requests, "get", lambda *a, **k: _FakeResp(503))
    with pytest.raises(utils.ErroRateLimit):
        prov.coletar_lote(["Petrobras"])


def test_serpapi_provider_erro_conexao_reexecuta(monkeypatch):
    # queda de rede é transitória: retenta e, se persistir, propaga (não crasha
    # o import; no run, o extrair a captura e conta pro circuit breaker)
    monkeypatch.setattr(utils.time, "sleep", lambda *_: None)
    chamadas = {"n": 0}

    def fake_get(*a, **k):
        chamadas["n"] += 1
        raise requests.exceptions.ConnectionError("No route to host")

    monkeypatch.setattr(trends.requests, "get", fake_get)
    prov = trends.SerpApiProvider("chave")
    with pytest.raises(requests.exceptions.ConnectionError):
        prov.coletar_lote(["Petrobras"])
    assert chamadas["n"] == config.SERPAPI_RETRY_TENTATIVAS  # foi retentado


class _ProviderQueSempreFalha:
    """Provider fake que estoura rate limit em todo lote (simula quota esgotada)."""

    tamanho_lote = 1
    delay_normal = (0.0, 0.0)

    def __init__(self):
        self.chamadas = 0

    def coletar_lote(self, termos):
        self.chamadas += 1
        raise utils.ErroRateLimit("quota esgotada")


def test_extrair_para_apos_falhas_consecutivas(monkeypatch, tmp_path):
    # não dorme entre lotes; para após 2 falhas seguidas em vez de moer tudo
    monkeypatch.setattr(trends.time, "sleep", lambda *_: None)
    monkeypatch.setattr(config, "TRENDS_MAX_FALHAS_CONSECUTIVAS", 2)
    monkeypatch.setattr(config, "DATA_RAW", tmp_path)  # cache vazio, sem colidir com dados reais
    fake = _ProviderQueSempreFalha()
    trends.extrair(date(1990, 1, 1), provider=fake)
    assert fake.chamadas == 2  # circuit breaker parou, não tentou os demais termos
