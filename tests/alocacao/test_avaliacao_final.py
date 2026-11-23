from alocacao import avaliacao_final


def test_relatorio_reproduz_os_numeros_da_v4(tmp_path):
    destino = tmp_path / "avaliacao.md"
    texto = avaliacao_final.gerar("v4", destino)
    assert destino.read_text(encoding="utf-8") == texto
    assert "| BL combined | +62,3% | +50,1% | -0,09 | -12,9% | 0,38 | +32,6% |" in texto
    assert "| **BL sem views (referência)** | +61,3% | +58,8% | -0,01 | -17,0% | 0,07 | +37,1% |" in texto
    assert "| Ibovespa | +53,4% | — | — | -17,9% | — | +36,4% |" in texto
    assert "| combined | +0,0238 | +0,0104 |" in texto
    assert "| combined | lstm |" in texto and "+0,0153 |" in texto
    assert "| v1 | redes sem treino efetivo, views cruas | -33,2% | -40,8% |" in texto
    assert "| v5 |" not in texto  # histórico para na versão pedida
