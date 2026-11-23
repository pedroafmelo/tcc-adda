"""Exporta para o apêndice os textos exatos enviados à LLM (Orleans #61, #106):
o prompt de sistema da rota Structured (base de conhecimento + instrução), a
mensagem por chamada, a assinatura base da rota DSPy e a instrução que o MIPRO
escolheu em cada rodada (programas compilados salvos). Gera arquivos .md nesta
pasta. Uso (da raiz):
uv run python -m analises.prompts_apendice.rodar"""

from __future__ import annotations

import inspect
from pathlib import Path

from mega_brain import dspy_pipeline, regeracao, structured_prompting

AQUI = Path(__file__).resolve().parent


def rodar() -> list[Path]:
    saidas = []

    base = structured_prompting.carregar_base_conhecimento()
    (AQUI / "A_base_de_conhecimento.md").write_text(
        "# Base de conhecimento enviada à LLM (schema + glossário + restrições técnicas)\n\n"
        "Igual nas duas rotas: no Structured Prompting compõe o prompt de sistema; na DSPy entra como campo de entrada.\n\n"
        "---\n\n" + base, encoding="utf-8")
    saidas.append(AQUI / "A_base_de_conhecimento.md")

    instrucao = structured_prompting._INSTRUCAO_TAREFA
    mensagem = inspect.getsource(structured_prompting.gerar_candidata)
    (AQUI / "B_structured_prompting.md").write_text(
        f"# Rota Structured Prompting\n\nModelo: `{structured_prompting.MODELO}`; thinking adaptativo, esforço médio, "
        "saída em JSON com schema (`code`, `justificativa`); prompt de sistema com cache.\n\n"
        "## Instrução da tarefa (final do prompt de sistema, depois da base de conhecimento)\n\n```text\n"
        f"{instrucao.strip()}\n```\n\n"
        "## Mensagem por chamada\n\nSem candidatas aceitas: `Gere uma nova feature candidata.` Com aceitas: "
        "`Gere uma nova feature candidata. Evite repetir uma ideia parecida com as já aceitas:` seguida da lista "
        "de justificativas aceitas na rodada.\n\n<details><summary>Código da chamada</summary>\n\n```python\n"
        f"{mensagem}```\n</details>\n", encoding="utf-8")
    saidas.append(AQUI / "B_structured_prompting.md")

    partes = [
        "# Rota DSPy (MIPROv2, modo light)\n",
        f"Modelo: `{dspy_pipeline.MODELO}`. Programa: `ChainOfThought(GerarFeatureSignature)`. O MIPRO otimiza só a instrução; "
        "a base de conhecimento e o contexto da rodada são campos de entrada imutáveis.\n",
        "## Assinatura base (antes da otimização)\n\n```python\n" + inspect.getsource(dspy_pipeline.GerarFeatureSignature) + "```\n",
    ]
    for rodada in (1, 2):
        programa = dspy_pipeline.carregar_programa(regeracao._pasta_programa(rodada))
        instrucao_otimizada = programa.predict.signature.instructions
        partes.append(f"## Instrução escolhida pelo MIPRO — rodada {rodada}\n\n```text\n{instrucao_otimizada.strip()}\n```\n")
    (AQUI / "C_dspy_mipro.md").write_text("\n".join(partes), encoding="utf-8")
    saidas.append(AQUI / "C_dspy_mipro.md")
    return saidas


if __name__ == "__main__":
    for caminho in rodar():
        print(caminho, caminho.stat().st_size, "bytes")
