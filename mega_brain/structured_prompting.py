"""Rota de Structured Prompting: template fixo + chamada à API do Claude
para gerar candidatas a feature. O prompt de sistema (base de conhecimento
+ contrato + restrições) é fixo entre chamadas — cacheável; a instrução por
chamada (evitar repetir ideia já aceita) vai na mensagem do usuário."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODELO = "claude-sonnet-5"

_KNOWLEDGE_BASE = Path(__file__).resolve().parent / "knowledge_base"

_INSTRUCAO_TAREFA = """\
Você é um especialista em finanças quantitativas gerando features candidatas \
para um modelo de previsão de retorno cross-sectional de ações do Ibovespa.

Escreva uma função Python `compute_feature(panel: pd.DataFrame) -> pd.Series` \
que segue exatamente o contrato abaixo:

- `panel` é um DataFrame com MultiIndex (ativo, data), colunas descritas em \
  schema.md.
- Retorne o sinal econômico BRUTO (não normalize — isso é feito depois, \
  automaticamente).
- O índice do retorno deve ser exatamente igual a `panel.index` — onde não \
  for possível calcular, use NaN, nunca omita a linha.
- Só pode usar `pandas` (`pd`), `numpy` (`np`), `math`, `scipy` (`sp`) e \
  `statsmodels` (`sm`) — sem import dentro do código, sem I/O.
- Sem look-ahead: toda janela de rolling/ewm deve ser não-negativa e usar \
  groupby('ativo') antes de qualquer operação temporal.

Justifique em 1-2 frases por que a feature deveria ter poder preditivo, \
usando o vocabulário econômico do glossário (ex.: "captura migração de \
atenção de notícia pra intenção de negociar"), não só descrevendo o cálculo.
"""


def carregar_base_conhecimento() -> str:
    """Concatena schema+glossário+restrições — sem a instrução da tarefa.
    Reaproveitado pela rota DSPy (mega_brain/dspy_pipeline.py): lá a
    instrução de tarefa vira o docstring otimizável do Signature, então só a
    base de conhecimento (regra técnica, imutável) entra como input field."""
    docs = ["schema.md", "glossario_economico.md", "restricoes_tecnicas.md"]
    partes = [(_KNOWLEDGE_BASE / doc).read_text(encoding="utf-8") for doc in docs]
    return "\n\n---\n\n".join(partes)


def construir_prompt_sistema() -> str:
    """Concatena a base de conhecimento (schema, glossário, restrições) com
    a instrução da tarefa. Fixo entre chamadas — cacheável."""
    return carregar_base_conhecimento() + "\n\n---\n\n" + _INSTRUCAO_TAREFA


_SCHEMA_SAIDA = {
    "type": "object",
    "properties": {
        "code": {
            "type": "string",
            "description": "Código Python completo da função compute_feature(panel).",
        },
        "justificativa": {
            "type": "string",
            "description": "1-2 frases sobre por que a feature deveria ter poder preditivo.",
        },
    },
    "required": ["code", "justificativa"],
    "additionalProperties": False,
}


def gerar_candidata(
    client: anthropic.Anthropic,
    justificativas_aceitas: list[str],
    ao_usar: Callable[[object], None] | None = None,
) -> tuple[str, str]:
    """Uma chamada = uma candidata. Retorna (code, justificativa) já
    parseado do JSON estruturado da resposta. `ao_usar` recebe o
    `response.usage` (tokens) -- é como a regeração registra o custo."""
    if justificativas_aceitas:
        lista = "\n".join(f"- {j}" for j in justificativas_aceitas)
        mensagem = (
            "Gere uma nova feature candidata. Evite repetir uma ideia "
            "parecida com as já aceitas:\n" + lista
        )
    else:
        mensagem = "Gere uma nova feature candidata."

    response = client.messages.create(
        model=MODELO,
        max_tokens=4096,
        thinking={"type": "adaptive"},
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": _SCHEMA_SAIDA},
        },
        system=[
            {
                "type": "text",
                "text": construir_prompt_sistema(),
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": mensagem}],
    )

    if ao_usar is not None:
        ao_usar(response.usage)
    texto = next(bloco.text for bloco in response.content if bloco.type == "text")
    dados = json.loads(texto)
    return dados["code"], dados["justificativa"]
