"""Testes da rota DSPy/MIPRO (mega_brain/dspy_pipeline.py).

Nenhum teste aqui faz chamada real de LM: dspy.utils.DummyLM cobre a
integração com dspy.ChainOfThought (mesmo espírito do MagicMock usado em
test_structured_prompting.py). A otimização de verdade (MIPROv2.compile) não
é testada aqui -- é uma chamada real de API, cara e lenta; é verificada
rodando de fato (mesmo padrão usado para validar o Structured Prompting)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import dspy
import numpy as np
import pandas as pd
import pytest
from dspy.utils import DummyLM

from mega_brain import dspy_pipeline, runner


def _alvo(panel: pd.DataFrame) -> pd.Series:
    """Alvo com Ibovespa sintético zerado (todos os ativos são membros)."""
    datas = panel.index.get_level_values("data").unique()
    return runner.calcular_alvo(panel, pd.Series(0.0, index=datas))


def _painel_com_n_meses(n: int) -> pd.DataFrame:
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-31", periods=n, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    return pd.DataFrame({"preco": rng.uniform(10, 100, len(index)), "peso_ibov": 1.0}, index=index)


CODE_VALIDO = """
def compute_feature(panel):
    preco = panel['preco']
    media_movel = preco.groupby(level='ativo').transform(
        lambda s: s.rolling(3).mean()
    )
    return preco / media_movel - 1
"""

CODE_INVALIDO_LOOKAHEAD = """
def compute_feature(panel):
    return panel['preco'].shift(-1)
"""


def test_construir_contexto_rodada_vazio():
    contexto = dspy_pipeline.construir_contexto_rodada([])
    assert "Nenhuma candidata aceita" in contexto


def test_construir_contexto_rodada_com_aceitas():
    contexto = dspy_pipeline.construir_contexto_rodada(["Feature A já aceita."])
    assert "Feature A já aceita." in contexto
    assert "evite repetir" in contexto.lower()


def test_gerar_candidata_dspy_parseia_resposta_estruturada():
    lm = DummyLM(
        [{"reasoning": "pensando...", "code": CODE_VALIDO, "justificativa": "Momentum de preço."}]
    )
    dspy.configure(lm=lm)
    programa = dspy.ChainOfThought(dspy_pipeline.GerarFeatureSignature)

    code, justificativa = dspy_pipeline.gerar_candidata_dspy(programa, [])

    assert code.strip().startswith("def compute_feature")
    assert justificativa == "Momentum de preço."


def test_gerar_candidata_dspy_remove_cerca_markdown_do_code():
    code_cercado = "```python\n" + CODE_VALIDO.strip() + "\n```"
    lm = DummyLM(
        [{"reasoning": "pensando...", "code": code_cercado, "justificativa": "Momentum de preço."}]
    )
    dspy.configure(lm=lm)
    programa = dspy.ChainOfThought(dspy_pipeline.GerarFeatureSignature)

    code, _ = dspy_pipeline.gerar_candidata_dspy(programa, [])

    assert code.startswith("def compute_feature")
    assert "```" not in code


def test_montar_trainset_varia_contexto_rodada_e_marca_inputs():
    justificativas = ["Ideia 1.", "Ideia 2.", "Ideia 3."]
    trainset = dspy_pipeline.montar_trainset(justificativas)

    assert len(trainset) == 4
    for exemplo in trainset:
        assert set(exemplo.inputs().keys()) == {"base_conhecimento", "contexto_rodada"}
    # a última rodada inclui todas as justificativas aceitas
    assert "Ideia 3." in trainset[-1]["contexto_rodada"]
    # a primeira rodada é a vazia
    assert "Nenhuma candidata aceita" in trainset[0]["contexto_rodada"]


def test_construir_metrica_penaliza_candidata_com_lookahead():
    panel = _painel_com_n_meses(12)
    retorno_futuro = _alvo(panel)
    metrica = dspy_pipeline.construir_metrica(panel, retorno_futuro)

    pred = SimpleNamespace(code=CODE_INVALIDO_LOOKAHEAD)
    assert metrica(example=None, pred=pred) == -1.0


def test_construir_metrica_pontua_candidata_valida():
    panel = _painel_com_n_meses(12)
    retorno_futuro = _alvo(panel)
    metrica = dspy_pipeline.construir_metrica(panel, retorno_futuro)

    pred = SimpleNamespace(code=CODE_VALIDO)
    resultado = metrica(example=None, pred=pred)

    assert isinstance(resultado, float)
    assert resultado != -1.0


def test_rodar_lote_dspy_salva_candidata_valida_no_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(12)
    retorno_futuro = _alvo(panel)

    programa = MagicMock(
        return_value=SimpleNamespace(code=CODE_VALIDO, justificativa="Momentum de preço.")
    )

    salvas = runner.rodar_lote_dspy(1, programa, panel, retorno_futuro)

    assert len(salvas) == 1
    assert salvas[0]["rota"] == "dspy"
    linhas = (tmp_path / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 1


def test_salvar_e_carregar_programa_preserva_instrucao(tmp_path, monkeypatch):
    monkeypatch.setattr(dspy_pipeline, "PROGRAMA_COMPILADO", tmp_path / "programa")

    programa = dspy.ChainOfThought(dspy_pipeline.GerarFeatureSignature)
    programa.predict.signature = programa.predict.signature.with_instructions(
        "Instrução otimizada de teste."
    )

    dspy_pipeline.salvar_programa(programa)
    carregado = dspy_pipeline.carregar_programa()

    assert carregado.predict.signature.instructions == "Instrução otimizada de teste."


def test_rodar_lote_dspy_nao_salva_candidata_que_falha_validacao(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(12)
    retorno_futuro = _alvo(panel)

    programa = MagicMock(
        return_value=SimpleNamespace(code=CODE_INVALIDO_LOOKAHEAD, justificativa="Look-ahead proposital.")
    )

    salvas = runner.rodar_lote_dspy(1, programa, panel, retorno_futuro)

    assert salvas == []
    assert not (tmp_path / "manifest.jsonl").exists()
