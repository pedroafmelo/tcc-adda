# -*- coding: UTF-8 -*-
"""
Pipe de validação das features criadas
"""
from __future__ import annotations
import ast
import pandas as pd
import numpy as np
import math
import statsmodels as sm
import scipy as sp
from data_extraction import config as data_config
from mega_brain import contract
from mega_brain.painel import JANELA_DESCOBERTA


BUILTINS_SEGUROS = {
    "len": len, "range": range, "min": min, "max": max,
    "abs": abs, "float": float, "int": int, "str": str,
    "bool": bool, "sum": sum, "round": round, "isinstance": isinstance,
}

CHAMADAS_PERIGOSAS = {"open", "eval", "exec", "__import__", "compile", "input"}


def executar_candidata(code: str, panel: pd.DataFrame) -> pd.Series:
    """Exec do código num namespace restrito e chamada de compute_feature(panel)."""
    namespace = {"__builtins__": BUILTINS_SEGUROS, "pd": pd, "np": np, 
                 "math": math, "sm": sm, "sp": sp}
    exec(code, namespace)
    if "compute_feature" not in namespace:
        raise ValueError("compute_feature não encontrada no código da candidata")
    try:
        return namespace["compute_feature"](panel)
    except Exception as e:
        raise ValueError(f"erro ao executar compute_feature: {e}") from e


def _e_negativo(no: ast.expr) -> bool:
    return isinstance(no, ast.UnaryOp) and isinstance(no.op, ast.USub)

def checar_sem_lookahead_estatico(code: str) -> None:
    """Analisa o código (sem executar) e rejeita padrões óbvios de look-ahead
    ou acesso perigoso: import, shift negativo, rolling(center=True), builtins
    perigosos."""
    try:
        arvore = ast.parse(code)
    except SyntaxError as e:
        raise ValueError(f"código da candidata não é Python válido: {e}") from e

    for no in ast.walk(arvore):
        if isinstance(no, (ast.Import, ast.ImportFrom)):
            raise ValueError("import não permitido dentro de compute_feature")

        if isinstance(no, ast.Call):
            if isinstance(no.func, ast.Name) and no.func.id in CHAMADAS_PERIGOSAS:
                raise ValueError(f"chamada não permitida: {no.func.id}")

            if isinstance(no.func, ast.Attribute) and no.func.attr == "shift":
                negativo_posicional = no.args and _e_negativo(no.args[0])
                negativo_kwarg = any(
                    kw.arg == "periods" and _e_negativo(kw.value) for kw in no.keywords
                )
                if negativo_posicional or negativo_kwarg:
                    raise ValueError("shift com deslocamento negativo (look-ahead)")

            if isinstance(no.func, ast.Attribute) and no.func.attr == "rolling":
                for kw in no.keywords:
                    if (
                        kw.arg == "center"
                        and isinstance(kw.value, ast.Constant)
                        and kw.value.value is True
                    ):
                        raise ValueError("rolling(center=True) usa dado futuro na janela")


def _truncar_painel(panel: pd.DataFrame, meses: int) -> pd.DataFrame:
    """Remove os últimos `meses` meses do painel."""
    datas = panel.index.get_level_values("data").unique().sort_values()
    corte = datas[:-meses][-1]
    return panel[panel.index.get_level_values("data") <= corte]


def checar_sem_lookahead_empirico(
    code: str, panel: pd.DataFrame, resultado_completo: pd.Series, meses_truncar: int = 6
) -> None:
    """Roda a candidata de novo num painel truncado e compara com o resultado
    do painel completo nas datas em comum — se divergir, há look-ahead."""
    panel_truncado = _truncar_painel(panel, meses_truncar)
    resultado_truncado = executar_candidata(code, panel_truncado)

    comum = resultado_completo.reindex(resultado_truncado.index)
    try:
        pd.testing.assert_series_equal(comum, resultado_truncado, check_names=False)
    except AssertionError as e:
        raise ValueError(f"possível look-ahead: {e}") from e

def checar_cobertura_minima(resultado: pd.Series, limiar: float = 0.5) -> None:
    """ Checa se feature criada tem cobertura mínima de dados válidos """

    if resultado.notna().mean() < limiar:
        raise ValueError(
            f"A feature criada possui uma cobertura menor que {limiar:.2%}."
            "Não faz sentido continuar com a feature"
        )


def recorte_redundancia(serie: pd.Series, panel: pd.DataFrame) -> pd.Series:
    """Recorte usado para medir redundância entre features: só a janela de
    descoberta (até 2021-12) e só os membros do índice no mês -- a decisão de
    aceitar/descartar uma feature não pode olhar valores de 2022 em diante."""
    datas = serie.index.get_level_values("data")
    elegivel = contract.elegibilidade(panel).reindex(serie.index, fill_value=False)
    return serie[(datas <= pd.Timestamp(JANELA_DESCOBERTA[1])) & elegivel]


LIMIAR_INVARIANCIA = 0.9999


def reescalar_trends(panel: pd.DataFrame, semente: int) -> pd.DataFrame:
    """Multiplica cada termo do Google Trends por uma constante em [0,5; 2]
    (empresa/ticker por ativo, setor por termo setorial, macro por coluna) --
    simula outra normalização do Google pelo pico da janela da coleta."""
    rng = np.random.default_rng(semente)
    novo = panel.copy()
    ativos = panel.index.get_level_values("ativo")
    for coluna in ("trends_empresa", "trends_ticker"):
        if coluna in panel:
            fator = pd.Series(rng.uniform(0.5, 2, ativos.nunique()), index=ativos.unique())
            novo[coluna] = panel[coluna] * ativos.map(fator).to_numpy()
    if "trends_setor" in panel:
        setor = {a.ticker: a.termo_setorial for a in data_config.carregar_universo()}
        termos = sorted({t for t in setor.values() if t})
        fator_setor = dict(zip(termos, rng.uniform(0.5, 2, len(termos))))
        novo["trends_setor"] = panel["trends_setor"] * np.array([fator_setor.get(setor.get(a), 1.0) for a in ativos])
    for coluna in [c for c in panel.columns if c.startswith("trends_macro_")]:
        novo[coluna] = panel[coluna] * rng.uniform(0.5, 2)
    return novo


def checar_invariancia_escala(code: str, panel: pd.DataFrame, n_reescalas: int = 3) -> None:
    """A feature não pode depender do NÍVEL do SVI: o Google divide cada termo
    pelo pico da janela da coleta (constante que depende do futuro). Exige que o
    valor normalizado não mude quando o Trends de cada termo é multiplicado por
    uma constante arbitrária (Spearman >= LIMIAR_INVARIANCIA nos membros)."""
    if "trends_" not in code:
        return
    elegivel = contract.elegibilidade(panel)
    original = contract.normalizar_cross_sectional(executar_candidata(code, panel), elegivel)
    for semente in range(n_reescalas):
        novo = contract.normalizar_cross_sectional(executar_candidata(code, reescalar_trends(panel, semente)), elegivel)
        par = pd.concat([original, novo], axis=1)[elegivel.reindex(original.index, fill_value=False)].dropna()
        correlacao = par.iloc[:, 0].corr(par.iloc[:, 1], method="spearman") if len(par) > 2 else float("nan")
        if not correlacao >= LIMIAR_INVARIANCIA:
            raise ValueError(
                f"A feature depende da escala (nível) do Google Trends (Spearman {correlacao:.4f} após reescala)."
            )


def checar_redundancia(
    resultado_normalizado: pd.Series, aceitas_normalizadas: list[pd.Series], limiar_corr: float = 0.95
) -> None:
    
    if any(abs(resultado_normalizado.corr(res, method="spearman")) >= limiar_corr for res in aceitas_normalizadas):
        raise ValueError(
            f"A feature criada possui uma correlação superior a {limiar_corr:.2%}."
            "com outras já criadas. Não faz sentido mantê-la."
        )
        

def validar_candidata(
    code: str, panel: pd.DataFrame, aceitas_normalizadas: list[pd.Series]
) -> pd.Series:
    """Roda o pipeline de validação completo, na ordem combinada, e devolve
    o sinal já normalizado — só chega aqui quem passou em tudo."""
    checar_sem_lookahead_estatico(code)
    raw = executar_candidata(code, panel)
    contract.validar_formato_saida(raw, panel)
    checar_sem_lookahead_empirico(code, panel, raw)
    checar_cobertura_minima(raw)
    checar_invariancia_escala(code, panel)
    normalizado = contract.normalizar_cross_sectional(raw, contract.elegibilidade(panel))
    checar_redundancia(
        recorte_redundancia(normalizado, panel), [recorte_redundancia(a, panel) for a in aceitas_normalizadas]
    )
    return normalizado