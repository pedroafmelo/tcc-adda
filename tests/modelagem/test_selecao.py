"""Testes da regra de seleção de modelo (registrada antes de rodar)."""

from __future__ import annotations

from modelagem import selecao


def test_vencedor_e_a_maior_nota():
    assert selecao.escolher_vencedor({"lstm": 0.50, "random_forest": 0.48, "xgboost": 0.30}) == "lstm"


def test_empate_vai_para_o_mais_simples():
    assert selecao.escolher_vencedor({"lstm": 0.50, "random_forest": 0.495, "gru": 0.499}) == "random_forest"


def test_nota_invalida_nao_vence():
    assert selecao.escolher_vencedor({"lstm": float("-inf"), "xgboost": -0.2}) == "xgboost"


def test_todas_as_notas_invalidas_nao_quebram_a_selecao():
    """Regressão: com todas as notas -inf (nenhum ponto da grade pontuou) o
    next() levantava StopIteration; fica o modelo mais simples presente."""
    assert selecao.escolher_vencedor({"lstm": float("-inf"), "xgboost": float("-inf")}) == "xgboost"


def test_trocar_de_protocolo_com_modelos_preenchidos_e_erro(tmp_path, monkeypatch):
    """A seleção pula configs já presentes: rodar a v6 por cima da v5 misturaria as duas."""
    import json

    import pandas as pd
    import pytest

    caminho = tmp_path / "configuracao_final.json"
    caminho.write_text(json.dumps({"modelos": {"combined": {"modelo": "gru"}}}))
    monkeypatch.setattr(selecao.runner, "calcular_alvo", lambda p: pd.Series(dtype=float))
    monkeypatch.setattr(selecao.consolidacao, "montar_configuracoes", lambda c: {"combined": []})

    with pytest.raises(ValueError):
        selecao.rodar(pd.DataFrame(), caminho, protocolo=selecao.PROTOCOLO_V6)
