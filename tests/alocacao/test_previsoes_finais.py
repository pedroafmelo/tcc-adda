"""Testes de alocacao/previsoes_finais.py -- o modelo de cada configuração
vem de configuracao_final.json, não de constante no código."""

from __future__ import annotations

import json

import pandas as pd

from alocacao import previsoes_finais
from modelagem import arvores, recorrentes


def test_previsoes_finais_le_modelo_e_params_da_configuracao(tmp_path, monkeypatch):
    caminho = tmp_path / "configuracao_final.json"
    caminho.write_text(json.dumps({
        "modelos": {
            "baseline": {"modelo": "random_forest", "params": {"n_estimators": 10, "max_depth": 3}},
            "dspy": {"modelo": "gru", "params": {"hidden_size": 8}},
        }
    }))
    monkeypatch.setattr(previsoes_finais.consolidacao, "montar_configuracoes",
                        lambda c: {"baseline": [], "dspy": []})
    monkeypatch.setattr(previsoes_finais.dados, "montar_matriz_features", lambda cfg, p: pd.DataFrame())
    monkeypatch.setattr(previsoes_finais.runner, "calcular_alvo", lambda p: pd.Series(dtype=float))
    monkeypatch.setattr(previsoes_finais.particao, "gerar_janelas_walk_forward", lambda *a, **k: [])
    usados = {}
    monkeypatch.setattr(previsoes_finais.orquestracao, "rodar_walk_forward",
                        lambda fn, X, y, j: usados.setdefault("tabular", fn))
    monkeypatch.setattr(previsoes_finais.orquestracao, "rodar_walk_forward_sequencial",
                        lambda fn, X, y, j, lookback: usados.setdefault("sequencial", fn))
    painel = pd.DataFrame(index=pd.MultiIndex.from_tuples([("A", pd.Timestamp("2022-01-01"))], names=["ativo", "data"]))

    previsoes_finais.gerar_previsoes(painel, caminho)

    assert usados["tabular"].func is arvores.prever_random_forest
    assert usados["tabular"].keywords == {"n_estimators": 10, "max_depth": 3}
    assert usados["sequencial"].func is recorrentes.prever_gru
    assert usados["sequencial"].keywords == {"hidden_size": 8}


def test_previsoes_finais_pode_usar_a_melhor_arvore(tmp_path, monkeypatch):
    caminho = tmp_path / "configuracao_final.json"
    caminho.write_text(json.dumps({"modelos": {"combined": {
        "modelo": "lstm", "params": {"hidden_size": 8},
        "melhor_arvore": {"modelo": "xgboost", "params": {"max_depth": 2}},
    }}}))
    monkeypatch.setattr(previsoes_finais.consolidacao, "montar_configuracoes", lambda c: {"combined": []})
    monkeypatch.setattr(previsoes_finais.dados, "montar_matriz_features", lambda cfg, p: pd.DataFrame())
    monkeypatch.setattr(previsoes_finais.runner, "calcular_alvo", lambda p: pd.Series(dtype=float))
    monkeypatch.setattr(previsoes_finais.particao, "gerar_janelas_walk_forward", lambda *a, **k: [])
    usados = {}
    monkeypatch.setattr(previsoes_finais.orquestracao, "rodar_walk_forward", lambda fn, X, y, j: usados.setdefault("fn", fn))
    painel = pd.DataFrame(index=pd.MultiIndex.from_tuples([("A", pd.Timestamp("2022-01-01"))], names=["ativo", "data"]))

    previsoes_finais.gerar_previsoes(painel, caminho, usar_arvore=True)

    assert usados["fn"].func is arvores.prever_xgboost
    assert usados["fn"].keywords == {"max_depth": 2}


def test_previsoes_finais_pode_gerar_so_algumas_configuracoes(tmp_path, monkeypatch):
    caminho = tmp_path / "configuracao_final.json"
    caminho.write_text(json.dumps({"modelos": {
        "baseline": {"modelo": "random_forest", "params": {}},
        "combined": {"modelo": "random_forest", "params": {}},
    }}))
    monkeypatch.setattr(previsoes_finais.consolidacao, "montar_configuracoes", lambda c: {"baseline": [], "combined": []})
    monkeypatch.setattr(previsoes_finais.dados, "montar_matriz_features", lambda cfg, p: pd.DataFrame())
    monkeypatch.setattr(previsoes_finais.runner, "calcular_alvo", lambda p: pd.Series(dtype=float))
    monkeypatch.setattr(previsoes_finais.particao, "gerar_janelas_walk_forward", lambda *a, **k: [])
    monkeypatch.setattr(previsoes_finais.orquestracao, "rodar_walk_forward", lambda fn, X, y, j: pd.Series(dtype=float))
    painel = pd.DataFrame(index=pd.MultiIndex.from_tuples([("A", pd.Timestamp("2022-01-01"))], names=["ativo", "data"]))

    assert list(previsoes_finais.gerar_previsoes(painel, caminho, apenas=["combined"])) == ["combined"]


def test_previsoes_finais_passam_o_protocolo_v6_do_json(tmp_path, monkeypatch):
    protocolo = {"alvo_treino": "z_mes", "sementes_previsao": [0, 1]}
    caminho = tmp_path / "configuracao_final.json"
    caminho.write_text(json.dumps({"protocolo": protocolo, "modelos": {"combined": {"modelo": "gru", "params": {"hidden_size": 8}}}}))
    monkeypatch.setattr(previsoes_finais.consolidacao, "montar_configuracoes", lambda c: {"combined": []})
    monkeypatch.setattr(previsoes_finais.dados, "montar_matriz_features", lambda cfg, p: pd.DataFrame())
    monkeypatch.setattr(previsoes_finais.runner, "calcular_alvo", lambda p: pd.Series(dtype=float))
    monkeypatch.setattr(previsoes_finais.particao, "gerar_janelas_walk_forward", lambda *a, **k: [])
    usados = {}
    monkeypatch.setattr(previsoes_finais.orquestracao, "prever_walk_forward",
                        lambda modelo, params, X, y, j, prot: usados.update(modelo=modelo, params=params, protocolo=prot))
    painel = pd.DataFrame(index=pd.MultiIndex.from_tuples([("A", pd.Timestamp("2022-01-01"))], names=["ativo", "data"]))

    previsoes_finais.gerar_previsoes(painel, caminho)

    assert usados == {"modelo": "gru", "params": {"hidden_size": 8}, "protocolo": protocolo}
