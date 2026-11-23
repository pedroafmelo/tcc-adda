"""Teste do prompt com a regra de escala do Trends (2026-11-23).

A rodada de tempo (`tempo_rodada.py`) mostrou que a regra de invariância à escala,
adotada na v5, estava na validação mas não no prompt: 48 de 90 tentativas da
Structured foram rejeitadas por ela. Com a regra já na base de conhecimento
(`mega_brain/knowledge_base/restricoes_tecnicas.md`), este teste roda 10 tentativas
da Structured com o mesmo código da esteira e mede a aceitação. Grava só em
`teste_prompt/` (manifesto, custos e tempos); não alimenta nada.
Uso (da raiz): uv run python -m analises.geracao_llm.teste_prompt_escala"""

from __future__ import annotations

from pathlib import Path

import anthropic

from mega_brain import painel, regeracao, runner, structured_prompting
from relatorio import tempos

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / "teste_prompt"
TENTATIVAS = 10
RODADA = 98  # marca do teste; as rodadas reais são 1 e 2, a de tempo é 99

if __name__ == "__main__":
    assert "Invariância à escala" in structured_prompting.carregar_base_conhecimento(), "a regra ainda não está no prompt"
    SAIDA.mkdir(exist_ok=True)
    regeracao.CUSTOS_V3 = SAIDA / "custos.jsonl"
    tempos.ARQUIVO = SAIDA / "tempos.jsonl"  # teste: fora do registro oficial de tempos
    panel = painel.construir_painel()
    client = anthropic.Anthropic()

    def gerar(justificativas: list[str]) -> tuple[str, str]:
        return structured_prompting.gerar_candidata(
            client, justificativas,
            ao_usar=lambda uso: regeracao._registrar_custo(
                "structured", RODADA, "geracao", structured_prompting.MODELO, uso.input_tokens, uso.output_tokens
            ),
        )

    with tempos.cronometro("llm_geracao", rota="structured", rodada=RODADA, n_aceitas=TENTATIVAS):
        aceitas = runner._rodar_lote_generico(
            TENTATIVAS, gerar, "structured", panel, runner.calcular_alvo(panel), RODADA, SAIDA / "manifest.jsonl", TENTATIVAS
        )
    print(f"aceitas: {len(aceitas)} de {TENTATIVAS}")
