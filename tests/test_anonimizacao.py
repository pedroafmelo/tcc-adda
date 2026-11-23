"""Teste do leitor de código usado no teste de anonimização (Orleans #121)."""

from __future__ import annotations

import importlib

anonimizacao = importlib.import_module("analises.anonimizacao.rodar")

CODIGO = '''
def compute_feature(panel):
    """Exemplo: busca por PETR4 (só documentação)."""
    # comentário citando Petrobras e 2021
    serie = panel["trends_ticker"]
    return serie.xs("VALE3", level="ativo").loc["2020-01"]
'''


def test_le_so_o_codigo_executavel():
    tokens = anonimizacao._tokens_executaveis(CODIGO)
    assert "VALE3" in tokens and "2020-01" in tokens  # literais executáveis entram
    assert not any("PETR4" in t for t in tokens)  # docstring fica de fora
    assert "Petrobras" not in tokens  # comentário fica de fora
