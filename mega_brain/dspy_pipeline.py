"""Rota DSPy/MIPRO: mesmo objetivo do Structured Prompting -- gerar
compute_feature(panel) candidatas -- mas a instrução de tarefa (docstring do
Signature) é otimizada automaticamente pelo MIPRO, usando o próprio score
(IC de Spearman + Sharpe, só na janela de descoberta) como função objetivo,
em vez de escrita à mão uma única vez.

`base_conhecimento` (schema+glossário+restrições) entra como INPUT FIELD, não
como parte do docstring -- o MIPRO só pode reescrever a instrução de "como
pensar a tarefa", nunca as regras técnicas (essas continuam fixas, vindas da
mesma base de conhecimento do Structured Prompting)."""

from __future__ import annotations

import os
from pathlib import Path

import dspy
import pandas as pd
from dotenv import load_dotenv

from mega_brain import scoring, validation
from mega_brain.painel import JANELA_DESCOBERTA, filtrar_janela
from mega_brain.structured_prompting import carregar_base_conhecimento

load_dotenv()

MODELO = "anthropic/claude-sonnet-5"
PROGRAMA_COMPILADO = Path(__file__).resolve().parent / "candidates" / "dspy_programa_compilado"


class GerarFeatureSignature(dspy.Signature):
    """Gere uma função compute_feature(panel) original, com racional
    econômico claro, seguindo as restrições técnicas fornecidas."""

    base_conhecimento: str = dspy.InputField(desc="schema+glossário+restrições, fixo")
    contexto_rodada: str = dspy.InputField(desc="candidatas já aceitas, evitar repetição")
    code: str = dspy.OutputField(desc="função compute_feature(panel) completa")
    justificativa: str = dspy.OutputField(desc="1-2 frases de racional econômico")


def configurar_lm() -> dspy.LM:
    """Configura o LM global do DSPy pro mesmo modelo do Structured
    Prompting (claude-sonnet-5) -- consistência entre rotas. Chamar uma vez
    antes de gerar_candidata_dspy/otimizar_programa numa rodada real; nos
    testes o LM configurado é sempre um dspy.utils.DummyLM.

    max_tokens=8192 (bem acima do 4096 do Structured Prompting): o
    ChainOfThought soma um campo "reasoning" antes de code/justificativa, e
    numa rodada real (2026-07-26) 4096 truncou respostas com frequência --
    algumas candidatas quebraram na validação por causa de código cortado no
    meio.

    cache=False: dspy.LM cacheia em disco por padrão (hash do prompt) --
    numa rodada real, duas chamadas de rodar_lote_dspy em processos
    separados geraram a MESMA candidata (id=36 e id=37, scores idênticos)
    porque a primeira candidata de cada lote sempre parte do mesmo
    contexto_rodada vazio. Sem cache, cada chamada de fato gera de novo."""
    lm = dspy.LM(
        MODELO, api_key=os.environ["ANTHROPIC_API_KEY"], max_tokens=8192, cache=False
    )
    dspy.configure(lm=lm)
    return lm


def salvar_programa(programa: dspy.Module, caminho: Path | None = None) -> None:
    """Persiste o programa compilado (instrução otimizada + demos) em disco
    -- MIPROv2.compile é caro (chamadas reais, ~10min na rodada de
    2026-07-26), não faz sentido recompilar toda vez que for gerar mais
    candidatas."""
    caminho = caminho or PROGRAMA_COMPILADO
    caminho.parent.mkdir(parents=True, exist_ok=True)
    programa.save(str(caminho), save_program=True)


def carregar_programa(caminho: Path | None = None) -> dspy.Module:
    """Carrega o programa compilado salvo por salvar_programa.

    allow_pickle=True: o artefato é sempre um arquivo que este próprio
    projeto gerou (salvar_programa), nunca uma fonte externa não confiável."""
    return dspy.load(str(caminho or PROGRAMA_COMPILADO), allow_pickle=True)


def construir_contexto_rodada(justificativas_aceitas: list[str]) -> str:
    """Mesma ideia da mensagem por chamada do Structured Prompting, só que
    aqui é um input field do Signature (dado), não parte do prompt fixo."""
    if not justificativas_aceitas:
        return "Nenhuma candidata aceita ainda nesta rodada."
    lista = "\n".join(f"- {j}" for j in justificativas_aceitas)
    return "Candidatas já aceitas, evite repetir uma ideia parecida:\n" + lista


def _remover_cerca_markdown(code: str) -> str:
    """DSPy não força json_schema como o Structured Prompting -- às vezes o
    campo `code` vem cercado em ```python ... ``` (formatação de markdown,
    não parte do código). Remove só isso; qualquer outro problema de sintaxe
    continua sendo pego (e rejeitado) por checar_sem_lookahead_estatico."""
    texto = code.strip()
    if not texto.startswith("```"):
        return texto
    linhas = texto.splitlines()[1:]
    if linhas and linhas[-1].strip() == "```":
        linhas = linhas[:-1]
    return "\n".join(linhas)


def gerar_candidata_dspy(
    programa: dspy.Module, justificativas_aceitas: list[str]
) -> tuple[str, str]:
    """Uma chamada = uma candidata -- mesma interface de
    structured_prompting.gerar_candidata; é o que runner.rodar_lote_dspy
    consome."""
    resultado = programa(
        base_conhecimento=carregar_base_conhecimento(),
        contexto_rodada=construir_contexto_rodada(justificativas_aceitas),
    )
    return _remover_cerca_markdown(resultado.code), resultado.justificativa


def construir_metrica(panel: pd.DataFrame, retorno_futuro: pd.Series):
    """Métrica do MIPRO: reaproveita validar_candidata + pontuar_candidata,
    igual ao runner -- só pontua na janela de descoberta (nunca na de
    avaliação, pra não vazar informação pra decisão de otimização). Falha em
    qualquer checagem de validação (compila, look-ahead, cobertura,
    redundância) vira penalidade -1.0.

    Redundância aqui é sempre contra um pool vazio -- é a instrução que está
    sendo otimizada, não uma sequência de aceites; a redundância entre
    candidatas de fato aceitas é responsabilidade do runner, na hora de
    popular o manifest."""
    retorno_descoberta = filtrar_janela(retorno_futuro, *JANELA_DESCOBERTA)

    def metrica(example, pred, trace=None) -> float:
        try:
            normalizado = validation.validar_candidata(pred.code, panel, [])
        except ValueError:
            return -1.0

        normalizado_descoberta = filtrar_janela(normalizado, *JANELA_DESCOBERTA)
        score = scoring.pontuar_candidata(normalizado_descoberta, retorno_descoberta)
        if pd.isna(score.ic_medio) or pd.isna(score.sharpe):
            return -1.0
        return score.ic_medio + score.sharpe

    return metrica


def montar_trainset(justificativas_aceitas: list[str]) -> list[dspy.Example]:
    """Não existe "label" tradicional -- é score econômico, não matching --
    então os exemplos só variam contexto_rodada, simulando diferentes pontos
    da sequência (rodada vazia, com poucas aceitas, com muitas aceitas), pra
    dar ao MIPRO diversidade de contexto contra a mesma instrução candidata."""
    base_conhecimento = carregar_base_conhecimento()
    n = len(justificativas_aceitas)
    rodadas = [
        [],
        justificativas_aceitas[: max(1, n // 3)] if n else [],
        justificativas_aceitas[: max(1, 2 * n // 3)] if n else [],
        justificativas_aceitas,
    ]
    return [
        dspy.Example(
            base_conhecimento=base_conhecimento,
            contexto_rodada=construir_contexto_rodada(rodada),
        ).with_inputs("base_conhecimento", "contexto_rodada")
        for rodada in rodadas
    ]


def otimizar_programa(
    panel: pd.DataFrame,
    retorno_futuro: pd.Series,
    justificativas_aceitas: list[str],
    auto: str = "light",
) -> dspy.Module:
    """Roda o MIPRO de verdade: compila um ChainOfThought(GerarFeatureSignature)
    otimizando só a instrução (docstring) pra maximizar IC+Sharpe médio no
    trainset -- base_conhecimento e contexto_rodada são input fields,
    imutáveis, o MIPRO nunca reescreve regra técnica. Requer LM já
    configurado (ver configurar_lm)."""
    programa = dspy.ChainOfThought(GerarFeatureSignature)
    metrica = construir_metrica(panel, retorno_futuro)
    trainset = montar_trainset(justificativas_aceitas)

    otimizador = dspy.MIPROv2(metric=metrica, auto=auto)
    return otimizador.compile(programa, trainset=trainset)
