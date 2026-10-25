from data_extraction import build_universo as bu


def test_limpar_ticker():
    assert bu.limpar_ticker("ALOS3<XBSP>") == "ALOS3"
    assert bu.limpar_ticker("PETR4") == "PETR4"


def test_limpar_nome_remove_sufixos():
    assert bu.limpar_nome("Ambev S/A") == "Ambev"
    assert bu.limpar_nome("Rumo S.A.") == "Rumo"
    assert bu.limpar_nome("Cogna ON") == "Cogna"
    assert bu.limpar_nome("JHSF Part") == "JHSF"


def test_limpar_nome_override():
    assert bu.limpar_nome("P.Acucar-Cbd") == "Pão de Açúcar"
    assert bu.limpar_nome("Sid Nacional") == "Siderúrgica Nacional"


def test_termo_setor_fallback():
    assert bu.termo_setor("Bebidas", "Consumo não cíclico") == "bebidas"
    assert bu.termo_setor("-", "Financeiro") == "financeiro"
    assert bu.termo_setor("-", "-") == ""  # ambos ausentes -> vazio (será ignorado)


def test_gerar_universo_dedup_e_formato(tmp_path):
    origem = tmp_path / "src.csv"
    origem.write_text(
        "Ativo,Nome,Classe,Subsetor Bovespa,Tipo de Ativo,Bolsa / Fonte,Setor Econômico|Bovespa\n"
        "PETR4<XBSP>,Petrobras,PN,Petróleo gás e biocombustíveis,Ação,Bovespa,Petróleo\n"
        "PETR4<XBSP>,Petrobras,PN,Petróleo gás e biocombustíveis,Ação,Bovespa,Petróleo\n"  # dup ticker
        "ITUB4<XBSP>,Itau Unibanco S/A,PN,Bancos,Ação,Bovespa,Financeiro\n",
        encoding="utf-8",
    )
    destino = tmp_path / "universo.csv"
    saida = bu.gerar_universo(origem, destino)
    assert list(saida.columns) == ["ticker", "empresa", "termo_setorial"]
    assert saida["ticker"].tolist() == ["PETR4", "ITUB4"]  # dedup por ticker
    assert saida.loc[saida["ticker"] == "ITUB4", "empresa"].iloc[0] == "Itau Unibanco"
    assert saida.loc[saida["ticker"] == "ITUB4", "termo_setorial"].iloc[0] == "bancos"
    assert destino.exists()
