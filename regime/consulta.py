"""Consulta ao regime de mercado (Etapa 4, SJM) para uso na Etapa 5 (Black-Litterman)."""

import json
from pathlib import Path

import pandas as pd

RESULTADOS = Path(__file__).resolve().parent / "resultados_v2"  # regime oficial (o que o backtest lê)


def regime_em(data_corte: pd.Timestamp, resultados_dir: Path | None = None) -> int:
    """Estado do regime (0=calmo, 1=estresse) em data_corte, segundo
    regime_avaliacao_online (regime/resultados_v2/regime_final.json, o oficial) --
    já decodificado causalmente (.predict_online()), sem look-ahead.

    `resultados_dir` permite apontar pra uma versão alternativa dos
    resultados (ex: regime/resultados/, a v1 antiga até 2024)
    sem mexer no default. Resolvido em tempo de chamada (não em tempo de
    definição da função), pra continuar valendo o monkeypatch de
    `consulta.RESULTADOS` já usado nos testes.

    Levanta KeyError se data_corte estiver fora da janela de avaliação
    (jan/2022-mai/2026, painel.JANELA_AVALIACAO) -- a função não deve ser chamada fora dela.
    """

    pasta = resultados_dir if resultados_dir is not None else RESULTADOS
    with open(pasta / "regime_final.json", "r") as file:
        data = json.load(file)

    regime = data["regime_avaliacao_online"][data_corte.strftime("%Y-%m-%d")]

    return regime