"""Passo 9 (execução) da Etapa 3: roda os 4 modelos (Random Forest, XGBoost,
LSTM, GRU) x as 4 configurações de features (Baseline/Structured/DSPy/
Combined, ver mega_brain/consolidacao.py) via walk-forward, na janela de
avaliação real (jan/2022-dez/2024), e salva os resultados brutos em
modelagem/resultados/resultados_avaliacao.json.

A tabela final comparativa e a discussão qualitativa (etapa_3.md seção 4:
"monte comigo uma comparação final") são redigidas depois, com o usuário, a
partir desse arquivo -- este script só produz os números."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd

from mega_brain import consolidacao, painel, runner
from modelagem import arvores, avaliacao, dados, orquestracao, particao, recorrentes

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_JSON = RESULTADOS_DIR / "resultados_avaliacao.json"
RESULTADOS_JSON_RESTRITO = RESULTADOS_DIR / "resultados_avaliacao_restrito.json"

LOOKBACK = 12

MODELOS_TABULARES = {
    "random_forest": arvores.prever_random_forest,
    "xgboost": arvores.prever_xgboost,
}
MODELOS_SEQUENCIAIS = {
    "lstm": recorrentes.prever_lstm,
    "gru": recorrentes.prever_gru,
}


def _registro(config: str, modelo: str, resultado: avaliacao.ResultadoModelo, segundos: float, n_features: int) -> dict:
    return {
        "config": config,
        "modelo": modelo,
        "n_features": n_features,
        "ic_medio": None if pd.isna(resultado.ic_medio) else float(resultado.ic_medio),
        "ic_std": None if pd.isna(resultado.ic_std) else float(resultado.ic_std),
        "sharpe": None if pd.isna(resultado.sharpe) else float(resultado.sharpe),
        "n_meses_previstos": int(resultado.ic_mensal.notna().sum()),
        "segundos": round(segundos, 1),
    }


def rodar_tudo(panel: pd.DataFrame, restringir_membros_ibov: bool = False) -> list[dict]:
    """O TREINO nunca muda entre as duas variantes: sempre usa
    `runner.calcular_retorno_futuro` (proxy) como alvo, pros modelos ficarem
    idênticos aos da rodada original (mesma seed, mesmo X, mesmo y).

    `restringir_membros_ibov=True` só muda o que é medido na AVALIAÇÃO: (1)
    filtra as previsões pra só os meses em que o ativo era membro real do
    Ibov (`dados.filtrar_membros_ibov`), e (2) pontua contra o benchmark
    real do índice (`runner.calcular_retorno_futuro_real`) em vez da proxy --
    ver .claude/etapa_3_status.md sobre por que isso não exige retreino."""
    retorno_futuro = runner.calcular_retorno_futuro(panel)

    if restringir_membros_ibov:
        retorno_ibov_futuro = painel.carregar_ibovespa()
        retorno_avaliacao = runner.calcular_retorno_futuro_real(panel, retorno_ibov_futuro)
    else:
        retorno_avaliacao = retorno_futuro

    configs = consolidacao.montar_configuracoes()
    datas = panel.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *painel.JANELA_AVALIACAO)

    resultados = []
    for nome_config, registros in configs.items():
        if not registros:
            continue
        X = dados.montar_matriz_features(registros, panel)

        for nome_modelo, modelo_fn in MODELOS_TABULARES.items():
            inicio = time.monotonic()
            previsoes = orquestracao.rodar_walk_forward(modelo_fn, X, retorno_futuro, janelas)
            if restringir_membros_ibov:
                previsoes = dados.filtrar_membros_ibov(previsoes, panel)
            resultado = avaliacao.avaliar_previsoes(previsoes, retorno_avaliacao)
            segundos = time.monotonic() - inicio
            resultados.append(_registro(nome_config, nome_modelo, resultado, segundos, len(registros)))
            print(f"[{segundos:6.1f}s] {nome_config}/{nome_modelo}: IC={resultado.ic_medio:.4f} Sharpe={resultado.sharpe:.4f}")

        for nome_modelo, modelo_fn in MODELOS_SEQUENCIAIS.items():
            inicio = time.monotonic()
            previsoes = orquestracao.rodar_walk_forward_sequencial(
                modelo_fn, X, retorno_futuro, janelas, LOOKBACK
            )
            if restringir_membros_ibov:
                previsoes = dados.filtrar_membros_ibov(previsoes, panel)
            resultado = avaliacao.avaliar_previsoes(previsoes, retorno_avaliacao)
            segundos = time.monotonic() - inicio
            resultados.append(_registro(nome_config, nome_modelo, resultado, segundos, len(registros)))
            print(f"[{segundos:6.1f}s] {nome_config}/{nome_modelo}: IC={resultado.ic_medio:.4f} Sharpe={resultado.sharpe:.4f}")

    return resultados


def salvar(resultados: list[dict], caminho: Path) -> None:
    RESULTADOS_DIR.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    panel = painel.construir_painel()
    dados.validar_painel(panel)

    print("=== variante original (universo estático, benchmark proxy) ===")
    resultados = rodar_tudo(panel, restringir_membros_ibov=False)
    salvar(resultados, RESULTADOS_JSON)
    print(f"Salvo em {RESULTADOS_JSON}\n")

    print("=== variante restrita (membros reais do Ibov, benchmark real) ===")
    resultados_restrito = rodar_tudo(panel, restringir_membros_ibov=True)
    salvar(resultados_restrito, RESULTADOS_JSON_RESTRITO)
    print(f"Salvo em {RESULTADOS_JSON_RESTRITO}")
