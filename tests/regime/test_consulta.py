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


def test_pasta_padrao_e_a_oficial_e_cobre_a_janela_de_avaliacao():
    """Regressão: o default apontava pra regime/resultados (v1, só 2022-2024)
    e o backtest com regime quebrava com KeyError em 2025-01. O default de
    leitura (consulta) e de escrita (executar) tem que ser a mesma pasta
    oficial, cobrindo a janela inteira."""
    from regime import executar, sjm

    assert consulta.RESULTADOS == executar.RESULTADOS
    for data in pd.date_range(sjm.INICIO_AVALIACAO, sjm.FIM_AVALIACAO, freq="MS"):
        assert consulta.regime_em(data) in (0, 1)
