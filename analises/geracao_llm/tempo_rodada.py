"""Teste de tempo da geração de features por LLM (opção A, 2026-11-23).

Uma rodada real completa (Structured -> MIPRO -> DSPy, meta de 30 aceitas por
rota) com o mesmo código da esteira, mas gravando manifesto, custos e programa
compilado nesta pasta (`rodada_tempo/`): não alimenta nada. As rodadas reais (1
e 2) rodaram antes do cronômetro existir; esta mede o tempo de parede de cada
fase, que vai para o registro oficial (relatorio/resultados/tempos_execucao.jsonl)
com rodada = 99. Começa do zero, como a rodada 1 (redundância só contra ela mesma).
Uso (da raiz): uv run python -m analises.geracao_llm.tempo_rodada"""

from __future__ import annotations

from pathlib import Path

from mega_brain import painel, regeracao, runner

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / "rodada_tempo"
RODADA = 99  # marca no registro de tempos; as rodadas reais são 1 e 2

if __name__ == "__main__":
    SAIDA.mkdir(exist_ok=True)
    regeracao.CUSTOS_V3 = SAIDA / "custos.jsonl"  # nada vai para os arquivos da v3
    regeracao._pasta_programa = lambda rodada: SAIDA / "programa_dspy"
    panel = painel.construir_painel()
    print(regeracao.rodar_rodada(RODADA, panel, runner.calcular_alvo(panel), manifest=SAIDA / "manifest.jsonl"))
