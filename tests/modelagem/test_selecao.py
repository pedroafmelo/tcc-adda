"""Testes da regra de seleção de modelo (registrada antes de rodar)."""

from __future__ import annotations

from modelagem import selecao


def test_vencedor_e_a_maior_nota():
    assert selecao.escolher_vencedor({"lstm": 0.50, "random_forest": 0.48, "xgboost": 0.30}) == "lstm"


def test_empate_vai_para_o_mais_simples():
    assert selecao.escolher_vencedor({"lstm": 0.50, "random_forest": 0.495, "gru": 0.499}) == "random_forest"


def test_nota_invalida_nao_vence():
    assert selecao.escolher_vencedor({"lstm": float("-inf"), "xgboost": -0.2}) == "xgboost"
