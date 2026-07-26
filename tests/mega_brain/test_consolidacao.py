"""Testes da consolidação (mega_brain/consolidacao.py) -- manifest sintético
em tmp_path, sem depender do manifest.jsonl real."""

from __future__ import annotations

import json

from mega_brain import consolidacao


def _escrever_manifest(tmp_path, registros: list[dict]):
    caminho = tmp_path / "manifest.jsonl"
    with caminho.open("w", encoding="utf-8") as arquivo:
        for r in registros:
            arquivo.write(json.dumps(r) + "\n")
    return caminho


def _registro(id_, rota, ic, sharpe):
    return {
        "id": id_, "rota": rota, "code": f"code-{id_}",
        "justificativa": f"just-{id_}", "ic_medio": ic, "sharpe": sharpe,
    }


def test_montar_configuracoes_baseline_inclui_tudo(tmp_path):
    registros = [
        _registro(0, "baseline", 0.01, 0.1),
        _registro(1, "baseline", -0.05, -0.5),
    ]
    caminho = _escrever_manifest(tmp_path, registros)

    configs = consolidacao.montar_configuracoes(caminho)

    assert len(configs["baseline"]) == 2


def test_montar_configuracoes_corta_top_n_por_score_e_ignora_none(tmp_path):
    registros = [_registro(i, "structured", i * 0.01, i * 0.1) for i in range(15)]
    registros.append(_registro(99, "structured", None, None))  # rejeitada, sem score
    caminho = _escrever_manifest(tmp_path, registros)

    configs = consolidacao.montar_configuracoes(caminho)

    assert len(configs["structured"]) == consolidacao.TOP_N_POR_ROTA
    # maior score é o id=14 (0.14 + 1.4); confirma ordenação decrescente
    assert configs["structured"][0]["id"] == 14
    assert configs["structured"][-1]["id"] == 5  # 10º melhor de 0..14
    assert all(r["id"] != 99 for r in configs["structured"])


def test_montar_configuracoes_combined_e_uniao_dos_dois_top_n(tmp_path):
    registros = [_registro(i, "structured", i * 0.01, i * 0.1) for i in range(12)]
    registros += [_registro(100 + i, "dspy", i * 0.02, i * 0.2) for i in range(12)]
    caminho = _escrever_manifest(tmp_path, registros)

    configs = consolidacao.montar_configuracoes(caminho)

    assert len(configs["combined"]) == len(configs["structured"]) + len(configs["dspy"])
    ids_combined = {r["id"] for r in configs["combined"]}
    assert ids_combined == {r["id"] for r in configs["structured"]} | {r["id"] for r in configs["dspy"]}
