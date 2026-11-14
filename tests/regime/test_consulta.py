"""Testes de regime/consulta.py."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from regime import consulta


@pytest.fixture
def resultados_falsos(tmp_path, monkeypatch):
    """Cria um regime_final.json de mentira em tmp_path e faz
    consulta.RESULTADOS apontar pra lá -- assim o teste nao depende do
    arquivo real (que pode mudar se a Etapa 4 for re-executada)."""
    conteudo = {
        "regime_avaliacao_online": {
            "2022-01-01": 0,
            "2022-02-01": 1,
        }
    }
    with open(tmp_path / "regime_final.json", "w") as file:
        json.dump(conteudo, file)

    monkeypatch.setattr(consulta, "RESULTADOS", tmp_path)


def test_regime_em_devolve_o_estado_da_data(resultados_falsos):
    assert consulta.regime_em(pd.Timestamp("2022-01-01")) == 0
    assert consulta.regime_em(pd.Timestamp("2022-02-01")) == 1


def test_regime_em_fora_da_janela_levanta_key_error(resultados_falsos):
    with pytest.raises(KeyError):
        consulta.regime_em(pd.Timestamp("2019-01-01"))
