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


def test_gerar_universo_usa_membros_desde_2010(tmp_path):
    """Universo = todo ativo com peso no Ibovespa em algum mês >= 2010-01;
    nome e setor vêm do cadastro de ações (acoes_completo)."""
    import pandas as pd

    col_peso = "Comp carteira|em %|Ibovespa"
    composicao = pd.DataFrame(
        {
            "Ativo": ["XXXX3<XBSP>", "XXXX3<XBSP>", "YYYY3<XBSP>", "YYYY3<XBSP>", "ZZZZ4<XBSP>"],
            "Data": ["Dez-2009", "Jan-2010", "Jun-2012", "Jul-2012", "Mar-2020"],
            col_peso: ["1,2", "-", "0,8", "-", "2,1"],
        }
    )
    acoes = pd.DataFrame(
        {
            "Ativo": ["XXXX3<XBSP>", "YYYY3<XBSP>", "ZZZZ4<XBSP>"],
            "Nome": ["Xis S/A", "Ipsilon ON", "Zeta"],
            "Subsetor Bovespa": ["Bebidas", "-", "Bancos"],
            "Setor Econômico|Bovespa": ["Consumo", "Financeiro", "Financeiro"],
        }
    )
    caminho_comp, caminho_acoes = tmp_path / "composicao.parquet", tmp_path / "acoes.parquet"
    composicao.to_parquet(caminho_comp)
    acoes.to_parquet(caminho_acoes)
    destino = tmp_path / "universo.csv"

    saida = bu.gerar_universo(caminho_comp, caminho_acoes, destino)

    assert list(saida.columns) == ["ticker", "empresa", "termo_setorial"]
    assert sorted(saida["ticker"]) == ["YYYY3", "ZZZZ4"]  # XXXX3 só foi membro em 2009
    assert saida.set_index("ticker").loc["YYYY3", "empresa"] == "Ipsilon"
    assert saida.set_index("ticker").loc["YYYY3", "termo_setorial"] == "financeiro"
    assert destino.exists()


def test_override_por_ticker_corrige_nome_e_setor():
    linha = {"ticker": "TNLP3", "empresa": "Telemar", "termo_setorial": ""}
    assert bu.aplicar_overrides_ticker(linha) == {"ticker": "TNLP3", "empresa": "Oi ação", "termo_setorial": "telecomunicações"}
    sem_override = {"ticker": "PETR4", "empresa": "Petrobras", "termo_setorial": "petróleo"}
    assert bu.aplicar_overrides_ticker(sem_override) == sem_override
