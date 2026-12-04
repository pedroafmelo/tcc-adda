"""Teste de robustez da DSPy (não substitui a v7): refaz a rodada 2 da rota DSPy com
o MIPROv2 completo (na oficial, 7 das 10 avaliações caíram por falta de crédito).

Tudo igual à rodada 2 oficial (21/11/2026), menos o MIPRO:
- base de conhecimento do commit b5e5784 (a das rodadas oficiais: nome ADFS, sem a
  regra de escala nem a orientação sobre os zeros), copiada em base_conhecimento_b5e5784/;
- validação da geração como em 91849e4 (sem o teste de escala, redundância na amostra
  toda); a regra de escala do Trends entra no Top-10, como na v5/v6/v7;
- MIPROv2 light, métrica IC médio + Sharpe na descoberta, claude-sonnet-5, trainset
  com as justificativas da Structured da rodada 2 oficial;
- meta de 30 aceitas, teto de 90 tentativas.

Fases (nesta ordem):
  uv run python -m analises.dspy_robustez.rodar conferir      # grátis: painel reproduz os scores oficiais?
  uv run python -m analises.dspy_robustez.rodar gerar --confirmar   # pago: MIPRO + 30 aceitas
  uv run python -m analises.dspy_robustez.rodar consolidar    # Top-10 e configuracao.json
  uv run python -m analises.dspy_robustez.rodar selecionar  # seleção (protocolo v6) só de DSPy e Combined
  uv run python -m adda train --config analises/dspy_robustez/config.yaml
  uv run python -m adda regime --config analises/dspy_robustez/config.yaml
  uv run python -m adda backtest --config analises/dspy_robustez/config.yaml
  uv run python -m analises.dspy_robustez.relatorio
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from adda import configuracao
from mega_brain import contract, runner, structured_prompting, validation
from relatorio import tempos

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
CONFIG = AQUI / "config.yaml"
BASE_OFICIAL = AQUI / "base_conhecimento_b5e5784"
MANIFEST_OFICIAL = RAIZ / "mega_brain" / "candidates" / "manifest_v3.jsonl"
CFG = configuracao.carregar(CONFIG)
tempos.ARQUIVO = CFG.pasta_saidas / "tempos_execucao.jsonl"  # não suja o registro de tempos da pesquisa
PASTA = CFG.pasta_artefatos / "features"
MANIFEST = PASTA / "manifest.jsonl"
CUSTOS = PASTA / "custos.jsonl"
PROGRAMA = PASTA / "dspy_programa_r2"
LOG_MIPRO = PASTA / "mipro.log"
ROTA_DESCARTADA = "dspy_r2_oficial"  # linhas da rodada 2 oficial: ficam no manifest, fora do Top-10


def validar_candidata_oficial(code: str, panel: pd.DataFrame, aceitas_normalizadas: list[pd.Series]) -> pd.Series:
    """validation.validar_candidata como estava nas rodadas oficiais (91849e4)."""
    validation.checar_sem_lookahead_estatico(code)
    raw = validation.executar_candidata(code, panel)
    contract.validar_formato_saida(raw, panel)
    validation.checar_sem_lookahead_empirico(code, panel, raw)
    validation.checar_cobertura_minima(raw)
    normalizado = contract.normalizar_cross_sectional(raw, contract.elegibilidade(panel))
    validation.checar_redundancia(normalizado, aceitas_normalizadas)
    return normalizado


def usar_protocolo_oficial() -> None:
    """Base de conhecimento e validação das rodadas oficiais (só neste processo)."""
    structured_prompting._KNOWLEDGE_BASE = BASE_OFICIAL
    validation.validar_candidata = validar_candidata_oficial


def painel_e_alvo():
    from mega_brain import painel

    configuracao.aplicar(CFG)
    panel = painel.construir_painel()
    return panel, runner.calcular_alvo(panel)


def conferir() -> None:
    """Repontua a rodada 2 oficial da DSPy com o painel e a validação de hoje: se os
    scores baterem com o manifest, a única diferença da rodada nova é o MIPRO."""
    from mega_brain import scoring
    from mega_brain.painel import JANELA_DESCOBERTA, filtrar_janela

    usar_protocolo_oficial()
    panel, alvo = painel_e_alvo()
    linhas = [r for r in runner._ler_manifest(MANIFEST_OFICIAL) if r["rota"] == "dspy" and r.get("rodada") == 2]
    alvo_d = filtrar_janela(alvo, *JANELA_DESCOBERTA)
    dif = 0.0
    for r in linhas:
        normal = validar_candidata_oficial(r["code"], panel, [])
        s = scoring.pontuar_candidata(filtrar_janela(normal, *JANELA_DESCOBERTA), alvo_d)
        dif = max(dif, abs(s.ic_medio - r["ic_medio"]), abs(s.sharpe - r["sharpe"]))
    print(f"{len(linhas)} candidatas repontuadas; maior diferença de IC/Sharpe contra o manifest: {dif:.2e}")
    assert dif < 1e-9, "o painel de hoje não reproduz os scores da rodada oficial"


def preparar_manifest() -> None:
    """Manifest da robustez = o oficial com a rodada 2 da DSPy marcada como descartada
    (ids 0..125 preservados; as candidatas novas recebem ids a partir de 126)."""
    if MANIFEST.exists():
        return
    PASTA.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("w", encoding="utf-8") as saida:
        for r in runner._ler_manifest(MANIFEST_OFICIAL):
            if r["rota"] == "dspy" and r.get("rodada") == 2:
                r["rota"] = ROTA_DESCARTADA
            saida.write(json.dumps(r, ensure_ascii=False) + "\n")


def gerar(confirmar: bool) -> None:
    import logging

    from mega_brain import dspy_pipeline, regeracao
    from relatorio.tempos import cronometro

    if not confirmar:
        sys.exit("fase paga (~US$ 7, até ~US$ 12): rode com --confirmar")
    usar_protocolo_oficial()
    preparar_manifest()
    regeracao.CUSTOS_V3 = CUSTOS
    panel, alvo = painel_e_alvo()
    lm = dspy_pipeline.configurar_lm()

    falhas: list[str] = []
    forward = lm.forward

    def forward_registrando(*args, **kwargs):  # erro da API (crédito, rede) nunca pode virar avaliação perdida
        try:
            return forward(*args, **kwargs)
        except Exception as erro:
            falhas.append(repr(erro))
            raise

    lm.forward = forward_registrando
    lm("Responda só: ok")  # sem crédito, para aqui antes de gastar com o MIPRO

    if not PROGRAMA.exists():
        manipulador = logging.FileHandler(LOG_MIPRO, encoding="utf-8")
        logging.getLogger("dspy").addHandler(manipulador)
        justificativas = [
            r["justificativa"] for r in runner._ler_manifest(MANIFEST_OFICIAL)
            if r["rota"] == "structured" and r.get("rodada") == 2
        ]
        inicio = len(lm.history)
        try:
            with cronometro("llm_mipro", rota="dspy", rodada=2, teste="robustez"):
                programa = dspy_pipeline.otimizar_programa(panel, alvo, justificativas)
        finally:
            regeracao._registrar_historico_dspy(lm, inicio, 2, "mipro")
            logging.getLogger("dspy").removeHandler(manipulador)
        if falhas:
            sys.exit(f"MIPRO com {len(falhas)} chamadas falhas na API (programa NÃO salvo): {falhas[:3]}")
        dspy_pipeline.salvar_programa(programa, PROGRAMA)
    programa = dspy_pipeline.carregar_programa(PROGRAMA)

    inicio = len(lm.history)
    try:
        with cronometro("llm_geracao", rota="dspy", rodada=2, teste="robustez"):
            runner._rodar_lote_generico(
                30, lambda j: dspy_pipeline.gerar_candidata_dspy(programa, j), "dspy", panel, alvo, 2, MANIFEST,
                regeracao.MULTIPLICADOR_TENTATIVAS * 30,
            )
    finally:
        regeracao._registrar_historico_dspy(lm, inicio, 2, "geracao")
    if falhas:
        sys.exit(f"geração com {len(falhas)} chamadas falhas na API; rode de novo para retomar: {falhas[:3]}")


def consolidar() -> None:
    """Top-10 por rota (regra de escala do Trends e redundância até 2021, como na
    v7) e configuracao.json; mantém os modelos da Baseline e da Structured (features
    iguais às oficiais) para o `adda select` refazer só DSPy e Combined."""
    from mega_brain import consolidacao

    panel, _ = painel_e_alvo()
    destino = CFG.pasta_artefatos / "configuracao.json"
    oficial = json.loads((RAIZ / "artefatos" / "v6" / "configuracao.json").read_text(encoding="utf-8"))
    destino.write_text(json.dumps({"views": oficial["views"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    nova = consolidacao.gerar_configuracao(MANIFEST, panel, destino)
    for rota in ("baseline", "structured"):
        assert nova["features"][rota] == oficial["features"][rota], f"{rota} deveria ser igual à oficial"
    nova["modelos"] = {r: oficial["modelos"][r] for r in ("baseline", "structured")}
    nova["protocolo"] = oficial["protocolo"]
    destino.write_text(json.dumps(nova, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(nova["features"], ensure_ascii=False))


def selecionar() -> None:
    """`adda select` refaria as 4 configurações; aqui Baseline e Structured
    mantêm a escolha oficial (mesmas features) e só DSPy e Combined são tunadas."""
    from modelagem import selecao

    panel, _ = painel_e_alvo()
    destino = CFG.pasta_artefatos / "configuracao.json"
    assert json.loads(destino.read_text(encoding="utf-8"))["protocolo"] == selecao.PROTOCOLO_V6
    selecao.EPOCAS_V6 = CFG.pasta_artefatos / "epocas_early_stopping.jsonl"  # não suja o registro oficial
    selecao.rodar(panel, caminho=destino, protocolo=selecao.PROTOCOLO_V6)


if __name__ == "__main__":
    fase = sys.argv[1]
    if fase == "conferir":
        conferir()
    elif fase == "gerar":
        gerar("--confirmar" in sys.argv)
    elif fase == "consolidar":
        consolidar()
    elif fase == "selecionar":
        selecionar()
    else:
        sys.exit(__doc__)
