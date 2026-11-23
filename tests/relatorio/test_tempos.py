import json

import pytest

from relatorio import tempos


def _linhas():
    return [json.loads(l) for l in tempos.ARQUIVO.read_text().splitlines()]


def test_cronometro_grava_etapa_detalhes_e_duracao():
    with tempos.cronometro("tuning", config="combined", modelo="lstm"):
        pass
    (linha,) = _linhas()
    assert linha["etapa"] == "tuning" and linha["config"] == "combined" and linha["modelo"] == "lstm"
    assert linha["segundos"] >= 0 and "inicio" in linha and "maquina" in linha


def test_cronometro_nao_grava_etapa_que_falhou():
    with pytest.raises(RuntimeError):
        with tempos.cronometro("painel"):
            raise RuntimeError("caiu")
    assert not tempos.ARQUIVO.exists()


def test_cronometro_funciona_como_decorador():
    @tempos.cronometro("regime_sjm")
    def f(x):
        return x + 1

    assert f(1) == 2 and f(2) == 3
    assert [l["etapa"] for l in _linhas()] == ["regime_sjm", "regime_sjm"]


def test_resumo_agrega_por_etapa_config_e_modelo():
    for s in (10.0, 20.0):
        tempos._gravar({"etapa": "tuning", "config": "combined", "modelo": "lstm", "segundos": s})
    tempos._gravar({"etapa": "painel", "segundos": 5.0})
    resumo = tempos.resumir().set_index("etapa")
    assert resumo.loc["tuning", "execucoes"] == 2 and resumo.loc["tuning", "media_s"] == 15.0
    assert resumo.loc["painel", "total_s"] == 5.0
