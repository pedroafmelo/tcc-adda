"""Etapa 5, passo 1: fecha os 4 representantes de retorno pra alimentar o
Black-Litterman -- tuning leve dos representantes de Baseline e Structured
(ambos Random Forest, ver .claude/etapa_5.md seção 2), mesmo protocolo já
usado em Combined/XGBoost e DSPy/LSTM na Etapa 3 (grid pequeno, janela de
tuning 2016-2021, avaliação honesta em 2022-2024, restrita aos membros reais
do Ibovespa)."""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

from mega_brain import consolidacao, painel, runner
from modelagem import arvores, avaliacao, dados, orquestracao, particao, tuning

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"


def _avaliar_restrito(modelo_fn, X, retorno_futuro, retorno_avaliacao, panel_df, janelas):
    previsoes = orquestracao.rodar_walk_forward(modelo_fn, X, retorno_futuro, janelas)
    previsoes = dados.filtrar_membros_ibov(previsoes, panel_df)
    return avaliacao.avaliar_previsoes(previsoes, retorno_avaliacao)


def rodar() -> dict:
    panel_df = painel.construir_painel()
    dados.validar_painel(panel_df)

    retorno_futuro = runner.calcular_retorno_futuro(panel_df)
    retorno_ibov_futuro = painel.carregar_ibovespa()
    retorno_avaliacao = runner.calcular_retorno_futuro_real(panel_df, retorno_ibov_futuro)

    configs = consolidacao.montar_configuracoes()
    datas = panel_df.index.get_level_values("data")
    janelas_avaliacao = particao.gerar_janelas_walk_forward(datas, *painel.JANELA_AVALIACAO)

    resultado = {}
    for nome_config in ("baseline", "structured"):
        X = dados.montar_matriz_features(configs[nome_config], panel_df)

        # de fábrica (mesmos hiperparâmetros já usados na tabela comparativa da Etapa 3)
        resultado_fixo = _avaliar_restrito(
            arvores.prever_random_forest, X, retorno_futuro, retorno_avaliacao, panel_df, janelas_avaliacao
        )

        # tuning leve -- mesmo protocolo de Combined/XGBoost e DSPy/LSTM
        melhores_params, score_tuning = tuning.tunar_random_forest(X, retorno_futuro, panel_df)
        modelo_tunado = partial(arvores.prever_random_forest, **melhores_params)
        resultado_tunado = _avaliar_restrito(
            modelo_tunado, X, retorno_futuro, retorno_avaliacao, panel_df, janelas_avaliacao
        )

        resultado[nome_config] = {
            "n_features": len(configs[nome_config]),
            "hiperparametros_fixos": {"n_estimators": 300, "max_depth": 5, "min_samples_leaf": 20},
            "hiperparametros_tunados": melhores_params,
            "score_tuning": round(score_tuning, 5),
            "fixo": {
                "ic_medio": round(float(resultado_fixo.ic_medio), 5),
                "sharpe": round(float(resultado_fixo.sharpe), 5),
            },
            "tunado": {
                "ic_medio": round(float(resultado_tunado.ic_medio), 5),
                "sharpe": round(float(resultado_tunado.sharpe), 5),
            },
        }
        print(
            f"{nome_config}: fixo IC={resultado_fixo.ic_medio:.4f} Sharpe={resultado_fixo.sharpe:.4f} | "
            f"tunado IC={resultado_tunado.ic_medio:.4f} Sharpe={resultado_tunado.sharpe:.4f} | "
            f"params={melhores_params}"
        )

    RESULTADOS_DIR.mkdir(exist_ok=True)
    with open(RESULTADOS_DIR / "tuning_baseline_structured.json", "w") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    return resultado


if __name__ == "__main__":
    rodar()
