"""Testes da consolidação (mega_brain/consolidacao.py) -- manifest e painel
sintéticos em tmp_path, sem depender dos arquivos reais."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from mega_brain import consolidacao

PRECO = "def compute_feature(panel):\n    return panel['preco']\n"
PRECO_DOBRO = "def compute_feature(panel):\n    return 2 * panel['preco']\n"  # correlação 1 com PRECO
VARIACAO = "def compute_feature(panel):\n    return panel['preco'].groupby(level='ativo').pct_change()\n"
VOL = "def compute_feature(panel):\n    return panel['preco'].groupby(level='ativo').transform(lambda s: s.rolling(3).std())\n"


def _painel():
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-01", periods=12, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    return pd.DataFrame({"preco": rng.uniform(10, 100, len(index)), "peso_ibov": 1.0}, index=index)


def _registro(id_, rota, code, score, rodada=1):
    return {"id": id_, "rota": rota, "rodada": rodada, "code": code,
            "justificativa": f"just-{id_}", "ic_medio": score, "sharpe": 0.0}


def test_top_n_pula_redundante():
    registros = [
        _registro(0, "structured", PRECO, 0.5),
        _registro(1, "structured", PRECO_DOBRO, 0.4),
        _registro(2, "structured", VARIACAO, 0.3),
    ]

    escolhidas = consolidacao.selecionar_top_n(registros, "structured", _painel(), n=2)

    assert [r["id"] for r in escolhidas] == [0, 2]


def test_top_n_com_poucas_sobreviventes_devolve_as_que_houver():
    registros = [
        _registro(0, "dspy", PRECO, 0.5),
        _registro(1, "dspy", VARIACAO, None),  # sem score: fora
        _registro(2, "structured", VOL, 0.9),  # outra rota: fora
    ]

    escolhidas = consolidacao.selecionar_top_n(registros, "dspy", _painel(), n=10)

    assert [r["id"] for r in escolhidas] == [0]


def test_montar_configuracoes_le_ids_da_configuracao_congelada(tmp_path):
    manifest = tmp_path / "manifest_v3.jsonl"
    registros = [
        _registro(0, "baseline", PRECO, 0.1, rodada=0),
        _registro(1, "structured", VARIACAO, 0.2),
        _registro(2, "dspy", VOL, 0.3),
    ]
    manifest.write_text("".join(json.dumps(r) + "\n" for r in registros))
    configuracao = tmp_path / "configuracao_final.json"
    configuracao.write_text(json.dumps({
        "manifest": str(manifest),
        "features": {"baseline": [0], "structured": [1], "dspy": [2], "combined": [1, 2]},
    }))

    configs = consolidacao.montar_configuracoes(configuracao)

    assert {k: [r["id"] for r in v] for k, v in configs.items()} == {
        "baseline": [0], "structured": [1], "dspy": [2], "combined": [1, 2],
    }
    assert configs["dspy"][0]["code"] == VOL


def test_quadro_variacao_mostra_origem_e_top_n_de_cada_rodada():
    registros = [
        _registro(0, "structured", PRECO, 0.5, rodada=1),
        _registro(1, "structured", VARIACAO, 0.4, rodada=2),
        _registro(2, "structured", VOL, 0.1, rodada=2),
    ]

    quadro = consolidacao.quadro_variacao(registros, "structured", _painel(), n=2)

    assert quadro["final_por_rodada"] == {1: 1, 2: 1}
    assert quadro["rodadas"][1]["ids"] == [0]
    assert quadro["rodadas"][2]["ids"] == [1, 2]
    assert quadro["rodadas"][2]["ic_medio"] == 0.25
    assert 0 <= quadro["similaridade_media"] <= 1


def test_top_n_descarta_feature_que_depende_do_nivel_do_svi():
    painel = _painel()
    painel["trends_ticker"] = np.random.RandomState(1).uniform(5, 100, len(painel))
    nivel = "def compute_feature(panel):\n    return panel['trends_ticker']\n"
    relativa = "def compute_feature(panel):\n    return panel['trends_ticker'].groupby(level='ativo').pct_change()\n"
    registros = [_registro(0, "structured", nivel, 0.9), _registro(1, "structured", relativa, 0.1)]

    assert [r["id"] for r in consolidacao.selecionar_top_n(registros, "structured", painel, n=1)] == [1]
