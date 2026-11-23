import pandas as pd
import pytest

TICKERS_REDUZIDOS = {"PETR4", "VALE3", "ITUB4", "ABEV3", "WEGE3", "BBDC4", "MGLU3", "LREN3"}


@pytest.fixture(autouse=True)
def _cli_nao_grava_tempos_em_saidas(monkeypatch):
    """A CLI aponta o cronômetro para saidas/<nome>/; nos testes ele fica no tmp do conftest raiz."""
    from adda import __main__ as cli

    monkeypatch.setattr(cli, "_redirecionar_tempos", lambda cfg: None)


@pytest.fixture(scope="session")
def economatica_reduzida(tmp_path_factory):
    """Snapshot real da Economatica reduzido a 8 ativos (o Ibovespa fica inteiro)."""
    from adda import conferencia
    from adda.configuracao import DATA_RAW
    from mega_brain import painel

    pasta = tmp_path_factory.mktemp("economatica_reduzida")
    for nome in conferencia.ARQUIVOS:
        df = pd.read_parquet(DATA_RAW / "economatica" / f"{nome}.parquet")
        if nome != "ibovespa":
            df = df[df.iloc[:, 0].map(painel._limpar_ticker).isin(TICKERS_REDUZIDOS)]
        df.to_parquet(pasta / f"{nome}.parquet", index=False)
    return pasta


@pytest.fixture(scope="session")
def universo_reduzido_csv(tmp_path_factory):
    from adda.configuracao import RAIZ

    universo = pd.read_csv(RAIZ / "data_extraction/universo_ibovespa.csv")
    caminho = tmp_path_factory.mktemp("universo") / "universo.csv"
    universo[universo["ticker"].isin(TICKERS_REDUZIDOS)].to_csv(caminho, index=False)
    return caminho
