"""Testes de mega_brain/regeracao.py -- sem API: gerador, MIPRO e LM falsos."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd

from mega_brain import dspy_pipeline, regeracao, runner, structured_prompting

FEATURES = [
    "def compute_feature(panel):\n    return panel['preco']\n",
    "def compute_feature(panel):\n    return panel['preco'].groupby(level='ativo').pct_change()\n",
    "def compute_feature(panel):\n"
    "    return panel['preco'].groupby(level='ativo').transform(lambda s: s.rolling(3).std())\n",
    "def compute_feature(panel):\n"
    "    return -panel['preco'].groupby(level='ativo').transform(lambda s: s.rolling(2).mean())\n",
]


def _painel():
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-31", periods=12, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    return pd.DataFrame({"preco": rng.uniform(10, 100, len(index)), "peso_ibov": 1.0}, index=index)


def test_rodar_rodada_compila_mipro_com_justificativas_da_rodada(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest_v3.jsonl"
    # linha de OUTRA rodada: não pode entrar no trainset do MIPRO desta
    manifest.write_text(
        json.dumps({"id": 0, "rota": "structured", "rodada": 2, "code": FEATURES[0],
                    "justificativa": "OUTRA", "ic_medio": 0.0, "sharpe": 0.0}) + "\n"
    )
    monkeypatch.setattr(regeracao, "CUSTOS_V3", tmp_path / "custos.jsonl")
    monkeypatch.setattr(regeracao, "_pasta_programa", lambda rodada: tmp_path / f"prog_r{rodada}")

    fila_s = iter([(FEATURES[0], "S1"), (FEATURES[1], "S2")])
    monkeypatch.setattr(structured_prompting, "gerar_candidata", lambda client, j, ao_usar=None: next(fila_s))
    capturado = {}

    def otimizar_falso(panel, alvo, justificativas, auto="light"):
        capturado["justificativas"] = list(justificativas)
        return "programa"

    monkeypatch.setattr(dspy_pipeline, "otimizar_programa", otimizar_falso)
    monkeypatch.setattr(dspy_pipeline, "salvar_programa", lambda programa, caminho=None: None)
    monkeypatch.setattr(dspy_pipeline, "configurar_lm", lambda: SimpleNamespace(history=[], model="falso"))
    fila_d = iter([(FEATURES[2], "D1"), (FEATURES[3], "D2")])
    monkeypatch.setattr(dspy_pipeline, "gerar_candidata_dspy", lambda programa, j: next(fila_d))

    panel = _painel()
    datas = panel.index.get_level_values("data").unique()
    alvo = runner.calcular_alvo(panel, pd.Series(0.0, index=datas))

    resumo = regeracao.rodar_rodada(1, panel, alvo, n_aceitas=2, manifest=manifest, client=object())

    assert capturado["justificativas"] == ["S1", "S2"]
    linhas = [json.loads(l) for l in manifest.read_text().splitlines()]
    da_rodada = [(l["rota"], l["justificativa"]) for l in linhas if l.get("rodada") == 1]
    assert da_rodada == [("structured", "S1"), ("structured", "S2"), ("dspy", "D1"), ("dspy", "D2")]
    assert resumo == {"structured": 2, "dspy": 2}


def test_gerar_candidata_repassa_uso_de_tokens():
    uso = SimpleNamespace(input_tokens=100, output_tokens=20)
    resposta = SimpleNamespace(
        content=[SimpleNamespace(type="text", text=json.dumps({"code": "x", "justificativa": "y"}))],
        usage=uso,
    )
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: resposta))
    recebido = []

    structured_prompting.gerar_candidata(client, [], ao_usar=recebido.append)

    assert recebido == [uso]
