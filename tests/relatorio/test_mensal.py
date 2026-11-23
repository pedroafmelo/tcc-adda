"""PDF mensal com dados sintéticos: 2 páginas, sem depender do painel real."""

from __future__ import annotations

import pandas as pd

from adda.alocar import Alocacao, mudancas
from alocacao.backtest import ResultadoMes
from relatorio import mensal


def _alocacao(anterior=True, avisos=("aviso de teste",)):
    ativos = [f"AT{i:02d}" for i in range(40)]
    pesos = pd.Series(1 / 40, index=ativos)
    r = ResultadoMes(pd.Timestamp("2026-05-01"), pesos, pesos, 1, 2.0, pesos * 0.01, pesos, pesos * 0.01, 2.5, -0.2, True,
                     0.0129, ["AT99"], [])
    ant = pesos.copy()
    ant.iloc[:5] = 0
    ant = ant / ant.sum()
    setores = pd.DataFrame({"carteira": [0.6, 0.4], "benchmark": [0.5, 0.5]}, index=["bancos", "energia"])
    return Alocacao(r.data, "combined", r, None, mudancas(pesos, ant if anterior else None), setores, list(avisos))


def test_pdf_tem_duas_paginas(tmp_path):
    from matplotlib.backends.backend_pdf import PdfPages  # noqa: F401 -- garante backend disponível

    destino = mensal.gerar_pdf(_alocacao(), tmp_path / "relatorio.pdf")
    conteudo = destino.read_bytes()
    assert conteudo.startswith(b"%PDF")
    assert conteudo.count(b"/Type /Page") - conteudo.count(b"/Type /Pages") == 2


def test_pdf_sem_mes_anterior_e_sem_avisos(tmp_path):
    destino = mensal.gerar_pdf(_alocacao(anterior=False, avisos=()), tmp_path / "r.pdf")
    assert destino.stat().st_size > 10_000


def test_mudancas_entradas_saidas_giro():
    atual = pd.Series({"A": 0.5, "B": 0.5, "C": 0.0})
    anterior = pd.Series({"A": 0.3, "C": 0.7})
    m = mudancas(atual, anterior)
    assert m["entradas"] == ["B"] and m["saidas"] == ["C"]
    assert m["aumentos"] == {"A": 0.2} and m["giro"] == 0.7
