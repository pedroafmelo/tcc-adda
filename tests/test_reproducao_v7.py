"""Critério de aceite da configuração oficial (v7 = v6 com volatilidade residual nas views):
o backtest da CLI com `config/v7.yaml` reproduz `alocacao/resultados/versoes/v7_*` e o
allocate é igual à linha do backtest. Mesmas tolerâncias de test_reproducao_v6 (o SJM e a
média-variância não dependem da volatilidade das views e ficam testados lá).
Lento (~1 min): `uv run pytest -m reproducao`."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from tests.test_reproducao_v6 import RAIZ, diferencas

OFICIAIS = {
    "calibradas": RAIZ / "alocacao/resultados/versoes/v7_rede_calibrada/comparacao_run_backtest.json",
    "sem_views": RAIZ / "alocacao/resultados/versoes/v7_sem_views_referencia/comparacao_run_backtest.json",
}

pytestmark = pytest.mark.reproducao


@pytest.fixture(scope="module")
def cfg():
    from adda import configuracao

    cfg = configuracao.carregar(configuracao.CONFIG_OFICIAL)
    assert cfg.nome == "v7" and cfg.alocacao.volatilidade_views == "residual"
    return cfg


@pytest.fixture(scope="module")
def bruto(cfg):
    from adda import backtest

    return backtest.rodar(cfg)


@pytest.mark.parametrize("doc", list(OFICIAIS))
def test_backtest_reproduz_o_json_oficial(bruto, doc):
    obtido = json.loads(json.dumps(bruto[doc], default=str))
    erros = diferencas(obtido, json.loads(OFICIAIS[doc].read_text(encoding="utf-8")))
    assert not erros, f"{len(erros)} diferença(s):\n" + "\n".join(sorted(erros)[:30])


def test_sem_views_igual_ao_da_v6():
    v6 = RAIZ / "alocacao/resultados/versoes/v6_sem_views_referencia/comparacao_run_backtest.json"
    assert json.loads(OFICIAIS["sem_views"].read_text()) == json.loads(v6.read_text())


@pytest.mark.parametrize("config, mes", [("combined", "2022-09"), ("combined", "2026-05"), ("dspy", "2024-07"),
                                         ("baseline", "2022-12")])
def test_allocate_igual_a_linha_do_backtest(cfg, bruto, config, mes):
    from adda import alocar

    a = alocar.calcular(cfg, mes, configuracao=config)
    linha = bruto["_pesos"]["bl"][f"{config}_com_regime"].loc[pd.Timestamp(f"{mes}-01")]
    pd.testing.assert_series_equal(a.atual.pesos.reindex(linha.index, fill_value=0.0), linha,
                                   check_exact=False, rtol=0, atol=1e-12, check_names=False)
