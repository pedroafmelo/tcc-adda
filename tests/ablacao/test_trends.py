"""Testes do executor da ablação por permutação (ablacao/trends.py)."""

from __future__ import annotations

import json

from ablacao import trends


def test_rodar_variante_retoma_sem_refazer_sementes_prontas(tmp_path):
    saida = tmp_path / "trends_por_ativo.jsonl"
    saida.write_text(json.dumps({"semente": 0, "variante": "por_ativo", "ic_medio": 0.01}) + "\n")
    chamadas = []

    def executor(panel_base, alvo, variante, semente):
        chamadas.append(semente)
        return {"semente": semente, "variante": variante, "ic_medio": 0.0}

    trends.rodar_variante("por_ativo", [0, 1, 2], saida, panel_base="painel", alvo="alvo", executor=executor)

    assert chamadas == [1, 2]
    linhas = [json.loads(l) for l in saida.read_text().splitlines()]
    assert [l["semente"] for l in linhas] == [0, 1, 2]
