"""Ablação por permutação do Trends sobre a configuração final (ver VERSAO), Combined.

Por semente: permuta a atenção no painel inteiro (variante "por_ativo" ou
"macro"), recalcula as features congeladas, retreina o modelo congelado em
walk-forward e avalia exatamente como a versão final -- IC das previsões e carteira
Black-Litterman com regime, com o IC de calibração das views CONGELADO no valor
original (mede a perda de informação com a mesma régua de confiança).
Resultados por semente em .jsonl (retomável)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import pandas as pd

from adda import configuracao
from analises.ablacao import permutacao
from alocacao import backtest, covariancia, executar_comparacao, previsoes_finais
from mega_brain import painel, runner
from modelagem import avaliacao
from relatorio.tempos import cronometro

RAIZ = Path(__file__).resolve().parents[2]  # raiz do repositório (este arquivo: analises/ablacao/trends.py)
RESULTADOS = Path(__file__).resolve().parent / "resultados"  # v4 guardada em resultados_v4/
VERSAO = "v7"  # configuração avaliada (pasta em alocacao/resultados/versoes); v6 guardada em resultados_v6/
REGIME_V2 = RAIZ / "regime" / "resultados_v2"
INICIO_HOLDOUT = "2025-01-01"
CONFIG = "combined"
PERMUTAR = {"por_ativo": permutacao.permutar_atencao_por_ativo, "macro": permutacao.permutar_atencao_macro}


def ic_congelado() -> float:
    modelos = json.loads(previsoes_finais.CONFIGURACAO_FINAL.read_text(encoding="utf-8"))["modelos"]
    return modelos[CONFIG]["ic_validacao"]


def avaliar(
    previsoes: pd.Series, panel_base: pd.DataFrame, alvo: pd.Series,
    regime_dir: Path = REGIME_V2, com_regime: bool = True,
) -> dict:
    """Mesmas métricas da versão final para uma série de previsões da Combined."""
    datas = previsoes.index.get_level_values("data")
    toda = avaliacao.avaliar_previsoes(previsoes, alvo)
    holdout = avaliacao.avaliar_previsoes(previsoes[datas >= INICIO_HOLDOUT], alvo)

    pesos = backtest.run_backtest(
        previsoes, panel_base, com_regime=com_regime, peso_maximo=0.10,
        regime_resultados_dir=regime_dir if com_regime else None, ic=ic_congelado(),
        params=configuracao.carregar().alocacao,  # oficial (v7): volatilidade residual nas views
    )
    retorno_futuro = covariancia.retorno_futuro_bruto(panel_base)
    cdi = panel_base["cdi"].groupby(level="data").first() / 100
    carteira = executar_comparacao._metricas(pesos, retorno_futuro, cdi)
    carteira_holdout = executar_comparacao._metricas(pesos, retorno_futuro, cdi, INICIO_HOLDOUT)
    # o max_drawdown de _metricas é do retorno bruto; aqui também o líquido, como o acumulado e o Sharpe
    bruto = backtest.retorno_carteira(pesos, retorno_futuro)
    liquido = backtest.retorno_liquido_de_custo(bruto, backtest.turnover_mensal(pesos), executar_comparacao.CUSTO_BPS)
    return {
        "ic_medio": float(toda.ic_medio),
        "ic_holdout": float(holdout.ic_medio),
        "sharpe_ls": float(toda.sharpe),
        "acumulado_bruto": carteira["acumulado_bruto"],
        "acumulado_liquido": carteira["acumulado_liquido"],
        "sharpe_liquido": carteira["sharpe_liquido"],
        "max_drawdown": carteira["max_drawdown"],
        "max_drawdown_liquido": float(backtest.drawdown_maximo(liquido)),
        "turnover_medio": carteira["turnover_medio"],
        "holdout_bruto": carteira_holdout["acumulado_bruto"],
    }


def rodar_semente(panel_base: pd.DataFrame, alvo: pd.Series, variante: str, semente: int) -> dict:
    with cronometro("ablacao_semente", variante=variante):
        permutado = PERMUTAR[variante](panel_base, semente)
        previsoes = previsoes_finais.gerar_previsoes(permutado, apenas=[CONFIG])[CONFIG]
        return {"semente": semente, "variante": variante, **avaliar(previsoes, panel_base, alvo)}


def rodar_variante(
    variante: str,
    sementes: list[int],
    saida: Path,
    panel_base: pd.DataFrame | None = None,
    alvo: pd.Series | None = None,
    executor: Callable = rodar_semente,
) -> None:
    """Roda as sementes que ainda não estão em `saida` (uma linha JSON por semente)."""
    prontas = set()
    if saida.exists():
        prontas = {json.loads(l)["semente"] for l in saida.read_text().splitlines() if l.strip()}
    faltam = [s for s in sementes if s not in prontas]
    if not faltam:
        return
    if panel_base is None:
        panel_base = painel.construir_painel()
        alvo = runner.calcular_alvo(panel_base)
    saida.parent.mkdir(parents=True, exist_ok=True)
    for semente in faltam:
        resultado = executor(panel_base, alvo, variante, semente)
        with saida.open("a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(resultado, ensure_ascii=False) + "\n")
        print(f"[{variante}] semente {semente}: {resultado}", flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=f"Ablação por permutação do Trends ({VERSAO}, Combined).")
    parser.add_argument("variante", choices=sorted(PERMUTAR))
    parser.add_argument("--sementes", type=int, default=50)
    args = parser.parse_args()
    rodar_variante(args.variante, list(range(args.sementes)), RESULTADOS / f"trends_{args.variante}.jsonl")
