"""Runner das três rotas (Structured Prompting, DSPy, Baseline): gera/obtém
candidatas, valida contra o painel real, pontua (IC de Spearman + Sharpe) e
salva as que passarem em `mega_brain/candidates/manifest.jsonl`."""

from __future__ import annotations

import inspect
import json
import re
from pathlib import Path
from typing import Callable

import anthropic
import dspy
import pandas as pd

from mega_brain import baseline, contract, dspy_pipeline, scoring, structured_prompting, validation
from mega_brain.painel import JANELA_DESCOBERTA, carregar_ibovespa, filtrar_janela

CANDIDATES_DIR = Path(__file__).resolve().parent / "candidates"
MANIFEST = CANDIDATES_DIR / "manifest.jsonl"

BASELINE_FEATURES: list[tuple[Callable[[pd.DataFrame], pd.Series], str]] = [
    (
        baseline.momentum_preco,
        "Momentum de preço 12m-1m (Jegadeesh-Titman): ações que subiram mais "
        "nos últimos 12 meses (excluindo o mês mais recente) tendem a continuar "
        "subindo no curto prazo.",
    ),
    (
        baseline.value_earnings_yield,
        "Value (earnings yield = 1/P_L): ações mais baratas em relação ao "
        "lucro que geram tendem a ter retorno esperado maior.",
    ),
    (
        baseline.size_valor_mercado,
        "Size: empresas menores tendem a ter retorno esperado maior que "
        "empresas grandes (small-cap premium).",
    ),
    (
        baseline.qualidade_roe,
        "Qualidade (ROE): empresas mais rentáveis sobre o patrimônio líquido "
        "tendem a superar empresas menos rentáveis.",
    ),
    (
        baseline.variacao_atencao_ticker,
        "Variação mensal da atenção do Google Trends pelo ticker, sem mais "
        "processamento -- referência pra medir se a atenção crua já tem poder "
        "preditivo por si só, sem o que Structured/DSPy fazem em cima dela.",
    ),
]


def calcular_retorno_futuro_real(panel: pd.DataFrame, retorno_ibov_futuro: pd.Series) -> pd.Series:
    """Retorno do ativo no mês seguinte menos o retorno do Ibovespa real no
    mesmo período (sem máscara de elegibilidade -- ver calcular_alvo)."""
    preco = panel["preco"]
    retorno = preco.groupby(level="ativo").transform(lambda s: s.shift(-1) / s - 1)
    datas = retorno.index.get_level_values("data")
    benchmark = pd.Series(datas.map(retorno_ibov_futuro), index=retorno.index)
    return retorno - benchmark


def calcular_alvo(panel: pd.DataFrame, retorno_ibov_futuro: pd.Series | None = None) -> pd.Series:
    """Alvo único da esteira (descoberta, MIPRO, tuning, treino, avaliação):
    excesso sobre o Ibovespa real, NaN onde o ativo não era membro do índice
    no mês -- assim nenhuma etapa treina ou pontua em quem só entraria (ou já
    saiu) do índice. `retorno_ibov_futuro` só é passado em teste."""
    if retorno_ibov_futuro is None:
        retorno_ibov_futuro = carregar_ibovespa()
    alvo = calcular_retorno_futuro_real(panel, retorno_ibov_futuro)
    return alvo.where(contract.elegibilidade(panel))


def _ler_manifest(manifest: Path) -> list[dict]:
    if not manifest.exists():
        return []
    with manifest.open(encoding="utf-8") as arquivo:
        return [json.loads(linha) for linha in arquivo if linha.strip()]


def _proximo_id(manifest: Path | None = None) -> int:
    """Continua a numeração do manifesto em vez de reiniciar do zero a cada
    lote (senão duas rodadas geram `id` duplicado)."""
    return len(_ler_manifest(manifest or MANIFEST))


def _rodar_lote_generico(
    n_aceitas: int,
    gerar_fn: Callable[[list[str]], tuple[str, str]],
    rota: str,
    panel: pd.DataFrame,
    retorno_futuro: pd.Series,
    rodada: int | None = None,
    manifest: Path | None = None,
    max_tentativas: int | None = None,
) -> list[dict]:
    """Laço comum às rotas: gera, valida, pontua só na janela de descoberta
    e grava no manifesto até ter `n_aceitas` aceitas ou esgotar
    `max_tentativas` gerações (padrão = `n_aceitas`, uma tentativa por vaga).
    `gerar_fn` isola a única diferença real entre as rotas -- como uma
    candidata é gerada. Rejeitadas só são logadas.

    Com `rodada`, cada linha ganha esse campo e o lote RETOMA: as aceitas que
    já estão no manifesto para (rota, rodada) contam na meta e entram no
    contexto (justificativas e filtro de redundância) -- uma rodada
    interrompida (erro de API, quota) continua de onde parou."""
    manifest = manifest or MANIFEST
    manifest.parent.mkdir(parents=True, exist_ok=True)
    max_tentativas = max_tentativas or n_aceitas
    elegivel = contract.elegibilidade(panel)

    existentes = [
        r for r in _ler_manifest(manifest) if rodada is not None and r["rota"] == rota and r.get("rodada") == rodada
    ]
    aceitas_normalizadas = [
        contract.normalizar_cross_sectional(validation.executar_candidata(r["code"], panel), elegivel)
        for r in existentes
    ]
    justificativas_aceitas = [r["justificativa"] for r in existentes]
    salvas: list[dict] = []
    tentativas = 0

    while len(existentes) + len(salvas) < n_aceitas and tentativas < max_tentativas:
        tentativas += 1
        code, justificativa = gerar_fn(justificativas_aceitas)

        try:
            normalizado = validation.validar_candidata(code, panel, aceitas_normalizadas)
        except ValueError as erro:
            print(f"[{rota} r{rodada} tentativa {tentativas}] rejeitada na validação: {erro}")
            continue

        # Pontuar só com a janela de descoberta (jan/2019-dez/2021) -- é a
        # única onde a decisão de aceitar/rejeitar pode se basear. O painel
        # usado pra CALCULAR a feature continua completo -- só o score é recortado.
        normalizado_descoberta = filtrar_janela(normalizado, *JANELA_DESCOBERTA)
        retorno_descoberta = filtrar_janela(retorno_futuro, *JANELA_DESCOBERTA)
        score = scoring.pontuar_candidata(normalizado_descoberta, retorno_descoberta)
        metadata = contract.CandidateMetadata(code=code, justificativa=justificativa, rota=rota)

        registro = {
            "id": _proximo_id(manifest),
            "rota": metadata.rota,
            "code": metadata.code,
            "justificativa": metadata.justificativa,
            "ic_medio": float(score.ic_medio) if pd.notna(score.ic_medio) else None,
            "sharpe": float(score.sharpe) if pd.notna(score.sharpe) else None,
        }
        if rodada is not None:
            registro["rodada"] = rodada
        with manifest.open("a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")

        aceitas_normalizadas.append(normalizado)
        justificativas_aceitas.append(justificativa)
        salvas.append(registro)
        print(f"[{rota} r{rodada} tentativa {tentativas}] aceita: IC={registro['ic_medio']} Sharpe={registro['sharpe']}")

    return salvas


def rodar_lote(
    n_candidatas: int,
    client: anthropic.Anthropic,
    panel: pd.DataFrame,
    retorno_futuro: pd.Series,
) -> list[dict]:
    """Gera `n_candidatas` via Structured Prompting."""

    def gerar_fn(justificativas_aceitas: list[str]) -> tuple[str, str]:
        return structured_prompting.gerar_candidata(client, justificativas_aceitas)

    return _rodar_lote_generico(n_candidatas, gerar_fn, "structured", panel, retorno_futuro)


def rodar_lote_dspy(
    n_candidatas: int,
    programa: dspy.Module,
    panel: pd.DataFrame,
    retorno_futuro: pd.Series,
) -> list[dict]:
    """Gera `n_candidatas` via DSPy/MIPRO. `programa` já deve estar
    compilado (dspy_pipeline.otimizar_programa) e o LM global do DSPy já
    configurado (dspy_pipeline.configurar_lm)."""

    def gerar_fn(justificativas_aceitas: list[str]) -> tuple[str, str]:
        return dspy_pipeline.gerar_candidata_dspy(programa, justificativas_aceitas)

    return _rodar_lote_generico(n_candidatas, gerar_fn, "dspy", panel, retorno_futuro)


def _codigo_como_compute_feature(func: Callable[[pd.DataFrame], pd.Series]) -> str:
    """Extrai o código fonte de uma função de mega_brain/baseline.py e
    renomeia pra compute_feature, o único nome que
    validation.executar_candidata reconhece -- assim as features manuais
    passam pelo EXATO mesmo pipeline de validação das candidatas geradas."""
    fonte = inspect.getsource(func)
    return re.sub(rf"^def {func.__name__}\(", "def compute_feature(", fonte, count=1)


def rodar_lote_baseline(panel: pd.DataFrame, retorno_futuro: pd.Series) -> list[dict]:
    """Roda as 5 features manuais clássicas (mega_brain/baseline.py) pelo
    mesmo pipeline de validação+scoring das rotas geradas -- garante que a
    comparação das 4 configurações no passo 8 seja apples-to-apples."""
    fila = iter(BASELINE_FEATURES)

    def gerar_fn(justificativas_aceitas: list[str]) -> tuple[str, str]:
        func, justificativa = next(fila)
        return _codigo_como_compute_feature(func), justificativa

    return _rodar_lote_generico(
        len(BASELINE_FEATURES), gerar_fn, "baseline", panel, retorno_futuro
    )
