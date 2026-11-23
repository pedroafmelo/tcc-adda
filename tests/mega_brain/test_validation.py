"""Testes do pipeline de validação (mega_brain/validation.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mega_brain import validation


def _painel_com_n_meses(n: int) -> pd.DataFrame:
    ativos = ["PETR4", "VALE3", "ITUB4"]
    datas = pd.date_range("2020-01-31", periods=n, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    return pd.DataFrame(
        {"preco": np.arange(len(index), dtype=float) + 1.0, "peso_ibov": 1.0},
        index=index,
    )


CODE_VALIDO = """
def compute_feature(panel):
    preco = panel['preco']
    media_movel = preco.groupby(level='ativo').transform(
        lambda s: s.rolling(3).mean()
    )
    return preco / media_movel - 1
"""


CODE_COM_IMPORT = """
import os

def compute_feature(panel):
    return panel['preco']
"""


CODE_COM_SHIFT_NEGATIVO = """
def compute_feature(panel):
    return panel['preco'].shift(-1)
"""


CODE_COM_ROLLING_CENTRALIZADO = """
def compute_feature(panel):
    preco = panel['preco']
    return preco.groupby(level='ativo').transform(
        lambda s: s.rolling(3, center=True).mean()
    )
"""


CODE_COM_CHAMADA_PERIGOSA = """
def compute_feature(panel):
    open('/etc/passwd')
    return panel['preco']
"""


CODE_COM_LOOKAHEAD_OCULTO = """
def compute_feature(panel):
    preco = panel['preco']
    maximo_historico = preco.groupby(level='ativo').transform('max')
    return preco / maximo_historico
"""


CODE_BAIXA_COBERTURA = """
def compute_feature(panel):
    preco = panel['preco']
    return preco.groupby(level='ativo').transform(
        lambda s: s.rolling(30).mean()
    )
"""


def test_estatico_aceita_codigo_valido():
    validation.checar_sem_lookahead_estatico(CODE_VALIDO)  # não deve lançar


def test_estatico_rejeita_import():
    with pytest.raises(ValueError, match="import"):
        validation.checar_sem_lookahead_estatico(CODE_COM_IMPORT)


def test_estatico_rejeita_shift_negativo():
    with pytest.raises(ValueError, match="shift"):
        validation.checar_sem_lookahead_estatico(CODE_COM_SHIFT_NEGATIVO)


def test_estatico_rejeita_rolling_centralizado():
    with pytest.raises(ValueError, match="center"):
        validation.checar_sem_lookahead_estatico(CODE_COM_ROLLING_CENTRALIZADO)


def test_estatico_rejeita_chamada_perigosa():
    with pytest.raises(ValueError, match="open"):
        validation.checar_sem_lookahead_estatico(CODE_COM_CHAMADA_PERIGOSA)


def test_estatico_rejeita_codigo_com_cerca_markdown_como_valueerror():
    # descoberto numa rodada real da rota DSPy: sem json_schema forçado, o
    # LLM às vezes devolve o code cercado em ```python ... ``` -- isso é
    # SyntaxError puro do ast.parse, precisa virar ValueError (rejeição
    # normal), não derrubar o lote inteiro.
    code_cercado = "```python\n" + CODE_VALIDO.strip() + "\n```"
    with pytest.raises(ValueError, match="não é Python válido"):
        validation.checar_sem_lookahead_estatico(code_cercado)


CODE_COM_ISINSTANCE = """
def compute_feature(panel):
    preco = panel['preco']
    if not isinstance(preco, pd.Series):
        raise TypeError('esperado Series')
    return preco.groupby(level='ativo').transform(lambda s: s.rolling(3).mean())
"""


def test_executar_candidata_permite_isinstance():
    # descoberto numa rodada real da rota DSPy: isinstance() é rejeitado por
    # NameError (não estava em BUILTINS_SEGUROS) mesmo sendo só introspecção,
    # sem I/O nem efeito colateral -- adicionado à allowlist.
    panel = _painel_com_n_meses(12)
    resultado = validation.executar_candidata(CODE_COM_ISINSTANCE, panel)
    assert isinstance(resultado, pd.Series)


def test_empirico_aceita_feature_sem_lookahead():
    panel = _painel_com_n_meses(12)
    resultado_completo = validation.executar_candidata(CODE_VALIDO, panel)

    validation.checar_sem_lookahead_empirico(
        CODE_VALIDO, panel, resultado_completo, meses_truncar=6
    )  # não deve lançar


def test_empirico_rejeita_lookahead_oculto():
    panel = _painel_com_n_meses(12)
    resultado_completo = validation.executar_candidata(CODE_COM_LOOKAHEAD_OCULTO, panel)

    with pytest.raises(ValueError, match="look-ahead"):
        validation.checar_sem_lookahead_empirico(
            CODE_COM_LOOKAHEAD_OCULTO, panel, resultado_completo, meses_truncar=6
        )


def test_cobertura_aceita_cobertura_suficiente():
    resultado = pd.Series([1.0, 2.0, np.nan, 4.0, 5.0])  # 80% válido

    validation.checar_cobertura_minima(resultado, limiar=0.5)  # não deve lançar


def test_cobertura_rejeita_cobertura_insuficiente():
    resultado = pd.Series([1.0, np.nan, np.nan, np.nan, np.nan])  # 20% válido

    with pytest.raises(ValueError, match="cobertura"):
        validation.checar_cobertura_minima(resultado, limiar=0.5)


def test_redundancia_aceita_correlacao_baixa():
    aceita = pd.Series([1.0, 5.0, 2.0, 4.0, 3.0])
    candidata = pd.Series([3.0, 1.0, 4.0, 1.0, 5.0])  # spearman ~ -0.56

    validation.checar_redundancia(candidata, [aceita], limiar_corr=0.95)  # não deve lançar


def test_redundancia_rejeita_correlacao_alta_positiva():
    aceita = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    candidata = aceita.copy()

    with pytest.raises(ValueError, match="correlação"):
        validation.checar_redundancia(candidata, [aceita], limiar_corr=0.95)


def test_redundancia_rejeita_correlacao_alta_negativa():
    aceita = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    candidata = -aceita  # sinal invertido, mesma informação

    with pytest.raises(ValueError, match="correlação"):
        validation.checar_redundancia(candidata, [aceita], limiar_corr=0.95)


def test_redundancia_detecta_correlacao_monotonica_nao_linear_via_spearman():
    # pearson(aceita, exp(aceita)) ~ 0.85 (abaixo do limiar);
    # spearman ~ 1.0 porque exp() preserva a ordem — só spearman pega isso.
    aceita = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    candidata = np.exp(aceita)

    with pytest.raises(ValueError, match="correlação"):
        validation.checar_redundancia(candidata, [aceita], limiar_corr=0.95)


def test_validar_candidata_aceita_feature_boa():
    panel = _painel_com_n_meses(12)

    resultado = validation.validar_candidata(CODE_VALIDO, panel, aceitas_normalizadas=[])

    assert isinstance(resultado, pd.Series)
    assert resultado.index.equals(panel.index)


def test_validar_candidata_rejeita_lookahead_estatico():
    panel = _painel_com_n_meses(12)

    with pytest.raises(ValueError, match="shift"):
        validation.validar_candidata(CODE_COM_SHIFT_NEGATIVO, panel, aceitas_normalizadas=[])


def test_validar_candidata_rejeita_baixa_cobertura():
    panel = _painel_com_n_meses(12)

    with pytest.raises(ValueError, match="cobertura"):
        validation.validar_candidata(CODE_BAIXA_COBERTURA, panel, aceitas_normalizadas=[])


def test_validar_candidata_rejeita_redundante():
    panel = _painel_com_n_meses(12)
    normalizado = validation.validar_candidata(CODE_VALIDO, panel, aceitas_normalizadas=[])

    with pytest.raises(ValueError, match="correlação"):
        validation.validar_candidata(CODE_VALIDO, panel, aceitas_normalizadas=[normalizado])


def test_redundancia_e_medida_so_na_descoberta_e_nos_membros():
    """Duas features idênticas até 2021 (e entre membros) são redundantes, mesmo
    que divirjam depois: o filtro não pode olhar dado de 2022 em diante nem
    linhas de quem não era membro do índice."""
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-01", "2023-12-01", freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    panel = pd.DataFrame({"preco": 1.0, "peso_ibov": 1.0}, index=index)
    panel.loc[("A5", slice(None)), "peso_ibov"] = np.nan  # A5 nunca é membro
    a = pd.Series(rng.standard_normal(len(index)), index=index)
    b = a.copy()
    depois = index.get_level_values("data") >= "2022-01-01"
    b[depois] = rng.standard_normal(depois.sum())  # diverge na avaliação
    b.loc["A5"] = rng.standard_normal(len(datas))  # e no não-membro

    assert abs(a.corr(b, method="spearman")) < 0.95  # no período todo, "não redundante"
    with pytest.raises(ValueError, match="correlação"):
        validation.checar_redundancia(
            validation.recorte_redundancia(b, panel), [validation.recorte_redundancia(a, panel)]
        )


def _painel_trends():
    ativos = [f"A{i}" for i in range(8)]
    datas = pd.date_range("2018-01-01", periods=36, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    base = rng.uniform(5, 100, len(index))
    return pd.DataFrame({
        "preco": rng.uniform(10, 50, len(index)), "peso_ibov": 1.0,
        "trends_ticker": base, "trends_empresa": base * 1.1, "trends_setor": 50.0,
    }, index=index)


def test_checar_invariancia_rejeita_nivel_do_svi_e_aceita_variacao_relativa():
    panel = _painel_trends()
    nivel = "def compute_feature(panel):\n    return panel['trends_ticker']\n"
    pontos = "def compute_feature(panel):\n    return panel['trends_ticker'].groupby(level='ativo').diff(3)\n"
    relativa = "def compute_feature(panel):\n    return panel['trends_ticker'].groupby(level='ativo').pct_change(3)\n"
    sem_trends = "def compute_feature(panel):\n    return panel['preco'].groupby(level='ativo').pct_change()\n"

    for code in (nivel, pontos):
        with pytest.raises(ValueError, match="escala"):
            validation.checar_invariancia_escala(code, panel)
    validation.checar_invariancia_escala(relativa, panel)  # não levanta
    validation.checar_invariancia_escala(sem_trends, panel)  # não usa Trends
