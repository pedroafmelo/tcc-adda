import pandas as pd

from data_extraction import config, trends


def test_construir_keywords_gera_3_por_ativo_mais_macro():
    universo = [config.Ativo("PETR4", "Petrobras", "petróleo")]
    kws = trends.construir_keywords(universo, ["Selic", "juros"])
    assert kws[:3] == [
        {"termo": "Petrobras", "categoria": "empresa", "ticker_ativo": "PETR4"},
        {"termo": "PETR4", "categoria": "ticker", "ticker_ativo": "PETR4"},
        {"termo": "petróleo", "categoria": "setor", "ticker_ativo": "PETR4"},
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
