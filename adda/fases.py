"""Atalhos da CLI para as fases do ciclo de pesquisa (offline): gerar features com
LLM, selecionar modelo e rodar as ablações. Reaproveitam os scripts da pesquisa;
o que muda é que gravam na pasta da versão do YAML (`artefatos/<nome>/`) e nunca
sobrescrevem os modelos congelados da v6 (`artefatos/v6`, usados pela oficial v7)."""

from __future__ import annotations

import json
import os

import pandas as pd

from adda.configuracao import Configuracao, ErroConfiguracao

CUSTO_ESTIMADO_RODADA_USD = 6.0  # ordem de grandeza observada na v3 (estimativa; confira os custos no painel da Anthropic)


def _nao_oficial(cfg: Configuracao, fase: str) -> None:
    if cfg.pasta_artefatos.name == "v6":
        raise ErroConfiguracao(f"`{fase}` refaria artefatos/v6, os modelos da configuração oficial congelada (v7); copie o YAML, mude `nome` "
                               "e não use `artefatos: v6`")


def _invalidar_modelos(cfg: Configuracao) -> None:
    """Configuração nova -> modelos e SJM antigos da pasta não valem mais."""
    caminho = cfg.pasta_artefatos / "manifesto.json"
    if caminho.exists():
        manifesto = json.loads(caminho.read_text(encoding="utf-8"))
        manifesto.pop("modelos", None)
        caminho.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")


def selecionar(cfg: Configuracao, panel: pd.DataFrame) -> None:
    """`adda select`: refaz a escolha de modelo/hiperparâmetros (protocolo v6) na
    janela de seleção, para as features da pasta (ou as oficiais, se a pasta não
    tiver features próprias). Grava em artefatos/<nome>/configuracao.json."""
    from adda import artefatos
    from modelagem import selecao

    _nao_oficial(cfg, "select")
    destino = cfg.pasta_artefatos / "configuracao.json"
    base = json.loads(artefatos.origem_configuracao(cfg).read_text(encoding="utf-8"))
    sem_escolha = {k: v for k, v in base.items() if k not in ("modelos", "protocolo")}  # senão a seleção pula tudo
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(sem_escolha, ensure_ascii=False, indent=2), encoding="utf-8")
    _invalidar_modelos(cfg)
    selecao.EPOCAS_V6 = cfg.pasta_artefatos / "epocas_early_stopping.jsonl"  # não suja o registro oficial
    selecao.rodar(panel, caminho=destino, protocolo=selecao.PROTOCOLO_V6)
    print(f"seleção gravada em {destino}; próximo passo: `adda train --config {cfg.caminho} --sobrescrever`")


def gerar_features(cfg: Configuracao, panel: pd.DataFrame, rodadas: int = 2, confirmar: bool = False) -> None:
    """`adda features`: ciclo de pesquisa com LLM (pago). Repontua as 5 features
    manuais, roda `rodadas` rodadas (Structured -> MIPRO -> DSPy) num manifest da
    pasta e consolida o Top-10 por rota em artefatos/<nome>/configuracao.json."""
    from dotenv import load_dotenv

    from mega_brain import consolidacao, regeracao, runner

    _nao_oficial(cfg, "features")
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise ErroConfiguracao("`features` usa a API da Anthropic: defina ANTHROPIC_API_KEY no .env (ver .env.example)")
    if not confirmar:
        raise ErroConfiguracao(f"`features` custa ~US$ {CUSTO_ESTIMADO_RODADA_USD * rodadas:.0f} ({rodadas} rodadas) e leva horas; "
                               "rode de novo com --confirmar")
    pasta = cfg.pasta_artefatos / "features"
    pasta.mkdir(parents=True, exist_ok=True)
    manifest = pasta / "manifest.jsonl"
    # shortcut: redireciona as constantes de módulo da pesquisa para a pasta da versão (só neste processo)
    regeracao.CUSTOS_V3 = pasta / "custos.jsonl"
    regeracao._pasta_programa = lambda rodada: pasta / f"dspy_programa_r{rodada}"
    alvo = runner.calcular_alvo(panel)
    if not manifest.exists():
        regeracao.repontuar_baseline(panel, alvo, manifest)
    for rodada in range(1, rodadas + 1):
        print(f"[features] rodada {rodada}: {regeracao.rodar_rodada(rodada, panel, alvo, manifest=manifest)}")
    destino = cfg.pasta_artefatos / "configuracao.json"
    if destino.exists():  # features novas -> a escolha de modelo antiga não vale
        antigo = json.loads(destino.read_text(encoding="utf-8"))
        destino.write_text(json.dumps({k: v for k, v in antigo.items() if k not in ("modelos", "protocolo")},
                                      ensure_ascii=False, indent=2), encoding="utf-8")
    consolidacao.gerar_configuracao(manifest, panel, destino)
    _invalidar_modelos(cfg)
    print(f"features consolidadas em {destino}; próximo passo: `adda select --config {cfg.caminho}`")


def ablar(cfg: Configuracao, tipo: str, sementes: int) -> None:
    """`adda ablate`: as ablações da v6 (permutação do Trends e regime sem atenção).
    Só para a configuração oficial (v7): os scripts estão presos a ela."""
    from analises.ablacao import regime as ablacao_regime, resumo, trends

    if not cfg.oficial:
        raise ErroConfiguracao("as ablações estão implementadas só para a configuração oficial (config/v7.yaml)")
    if tipo.startswith("trends_"):
        variante = tipo.removeprefix("trends_")
        trends.rodar_variante(variante, list(range(sementes)), trends.RESULTADOS / f"trends_{variante}.jsonl")
    elif tipo == "regime":
        ablacao_regime.rodar()
    else:
        resumo.rodar()
        print((trends.RESULTADOS / "ablacoes.md").read_text(encoding="utf-8"))
