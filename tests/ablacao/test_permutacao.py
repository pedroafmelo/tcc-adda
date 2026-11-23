"""Testes das permutações de atenção usadas nas ablações (analises/ablacao/permutacao.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from analises.ablacao import permutacao

POR_ATIVO = ["trends_empresa", "trends_ticker", "trends_setor"]
MACRO = ["trends_macro_crise", "trends_macro_dolar"]


def _painel(n_ativos=6, n_meses=5, seed=0):
    rng = np.random.RandomState(seed)
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range("2020-01-01", periods=n_meses, freq="MS")
    indice = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    painel = pd.DataFrame(index=indice)
    for col in POR_ATIVO:
        painel[col] = rng.uniform(0, 100, len(indice))
    painel.loc[("A5", slice(None)), POR_ATIVO] = np.nan  # um ativo sem atenção
    painel.loc[("A4", datas[0]), "trends_setor"] = np.nan  # linha incompleta
    macro_por_mes = pd.DataFrame(rng.uniform(0, 100, (n_meses, len(MACRO))), index=datas, columns=MACRO)
    for col in MACRO:
        painel[col] = painel.index.get_level_values("data").map(macro_por_mes[col])
    painel["preco"] = rng.uniform(10, 50, len(indice))
    return painel


def test_por_ativo_so_troca_valores_entre_quem_tem_dado_no_mes():
    painel = _painel()
    permutado = permutacao.permutar_atencao_por_ativo(painel, semente=1)

    for data, mes in painel.groupby(level="data"):
        mes_p = permutado.xs(data, level="data")
        mes_o = mes.droplevel("data")
        completos = mes_o[POR_ATIVO].notna().all(axis=1)
        # quem não tinha as três preenchidas fica exatamente como estava
        pd.testing.assert_frame_equal(mes_p.loc[~completos, POR_ATIVO], mes_o.loc[~completos, POR_ATIVO])
        # quem tinha continua tendo, e o conjunto de trios do mês é o mesmo
        trios_o = sorted(map(tuple, mes_o.loc[completos, POR_ATIVO].to_numpy()))
        trios_p = sorted(map(tuple, mes_p.loc[completos, POR_ATIVO].to_numpy()))
        assert trios_o == trios_p  # as três colunas trocam JUNTAS
    assert not permutado[POR_ATIVO].equals(painel[POR_ATIVO])
    pd.testing.assert_frame_equal(permutado.drop(columns=POR_ATIVO), painel.drop(columns=POR_ATIVO))


def test_macro_embaralha_meses_com_a_mesma_ordem_em_todas_as_colunas():
    painel = _painel()
    permutado = permutacao.permutar_atencao_macro(painel, semente=1)

    por_mes_o = painel[MACRO].groupby(level="data").first()
    por_mes_p = permutado[MACRO].groupby(level="data").first()
    assert permutado[MACRO].groupby(level="data").nunique().max().max() == 1  # segue broadcast
    # cada mês permutado recebeu a LINHA inteira de algum mês original
    linhas_o = {tuple(v) for v in por_mes_o.to_numpy()}
    assert {tuple(v) for v in por_mes_p.to_numpy()} == linhas_o
    assert not por_mes_p.equals(por_mes_o)
    pd.testing.assert_frame_equal(permutado.drop(columns=MACRO), painel.drop(columns=MACRO))


def test_mesma_semente_mesmo_painel_sementes_diferentes_paineis_diferentes():
    painel = _painel()
    for permutar in (permutacao.permutar_atencao_por_ativo, permutacao.permutar_atencao_macro):
        pd.testing.assert_frame_equal(permutar(painel, 7), permutar(painel, 7))
        assert not permutar(painel, 7).equals(permutar(painel, 8))
