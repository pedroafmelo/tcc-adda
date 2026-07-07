from pathlib import Path

from data_extraction import config


def test_universo_default_tem_cinco_ativos(tmp_path: Path):
    # sem CSV (caminho inexistente) -> cai no UNIVERSO_DEFAULT
    universo = config.carregar_universo(tmp_path / "nao_existe.csv")
    tickers = [a.ticker for a in universo]
    assert tickers == ["PETR4", "VALE3", "ITUB4", "BBDC4", "ABEV3"]
    petr = universo[0]
    assert petr.empresa == "Petrobras"
    assert petr.termo_setorial == "petróleo"


def test_carregar_universo_de_csv(tmp_path: Path):
    csv = tmp_path / "univ.csv"
    csv.write_text(
        "ticker,empresa,termo_setorial\nWEGE3,WEG,motores\nMGLU3,Magalu,varejo\n",
        encoding="utf-8",
    )
    universo = config.carregar_universo(csv)
    assert [a.ticker for a in universo] == ["WEGE3", "MGLU3"]
    assert universo[1].termo_setorial == "varejo"


def test_termos_macro_e_sgs():
    assert config.TERMOS_MACRO == [
        "Selic", "inflação", "dólar", "crise", "recessão", "juros",
    ]
    assert config.SGS_CODES == {
        "selic_meta": 432, "selic_diaria": 11, "cdi": 12, "ipca": 433, "igpm": 189,
    }


def test_timeframe_estavel_no_mes():
    inicio, fim = config.TIMEFRAME.split(" ")
    assert inicio == config.DATA_INICIO
    assert fim.endswith("-01")  # termina no 1º dia do mês -> estável dentro do mês


def test_dadosdemercado_defaults():
    assert config.DADOSDEMERCADO_BASE_URL == "https://api.dadosdemercado.com.br/v1"
    assert config.DADOSDEMERCADO_INVESTORS_PATH == "/investors"
    assert config.INVESTOR_FIELD_MAP["foreigners"] == "estrangeiro"
    assert config.INVESTOR_FIELD_MAP["financial_institutions"] == "inst_financeira"
