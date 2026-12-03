"""Artefatos persistidos do ADDA (`artefatos/<nome>/`): features aprovadas,
configuração da seleção, modelos por bloco anual e o SJM ajustado.

    manifesto.json          o que foi treinado, com qual YAML (hash) e quais versões
    configuracao.json       cópia da configuração da seleção (features, modelos, protocolo, ICs)
    features_aprovadas.json registros das features usadas (id, rota, código, justificativa)
    modelos/<config>/<ano>.joblib   ensemble de sementes do bloco anual
    regime/sjm.joblib       SJM + clipper + scaler

Os artefatos só valem para o `treino`/`dados` com que foram gerados: o hash
desses blocos do YAML fica no manifesto e é conferido ao carregar."""

from __future__ import annotations

import json
import platform
import shutil
from dataclasses import dataclass
from datetime import datetime
from importlib import metadata
from pathlib import Path

import joblib
import pandas as pd

from adda.configuracao import CONFIG_V6, Configuracao, ErroConfiguracao, hash_treino_dados
from mega_brain import consolidacao, runner
from modelagem import dados, particao, persistencia
from modelagem.particao import JanelaWalkForward

CONFIGURACAO_OFICIAL = consolidacao.CONFIGURACAO_FINAL
LIBS = ("numpy", "pandas", "scikit-learn", "xgboost", "torch", "jumpmodels", "cvxpy", "riskfolio-lib")


@dataclass
class Artefatos:
    pasta: Path
    manifesto: dict
    configuracao: dict
    features: dict[str, list[dict]]
    modelos: dict[str, dict[int, list]]
    sjm: dict | None


def _ler_json(caminho: Path) -> dict:
    return json.loads(caminho.read_text(encoding="utf-8"))


def _gravar_json(caminho: Path, conteudo) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(conteudo, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _manifesto(pasta: Path) -> dict:
    caminho = pasta / "manifesto.json"
    return _ler_json(caminho) if caminho.exists() else {}


def _versoes() -> dict:
    versoes = {"python": platform.python_version(), "plataforma": platform.platform()}
    for lib in LIBS:
        try:
            versoes[lib] = metadata.version(lib)
        except metadata.PackageNotFoundError:
            versoes[lib] = None
    return versoes


def _proteger_oficiais(cfg: Configuracao) -> None:
    if cfg.pasta_artefatos.name == "v6" and cfg.caminho.resolve() != CONFIG_V6.resolve():
        raise ErroConfiguracao("os artefatos oficiais (artefatos/v6) só podem ser gerados com config/v6.yaml; "
                               "no seu YAML use outro `nome` e tire `artefatos: v6` para treinar")


def origem_configuracao(cfg: Configuracao) -> Path:
    """Configuração da seleção a treinar: a da pasta (vinda de `adda select`) ou,
    se não houver, a oficial congelada."""
    local = cfg.pasta_artefatos / "configuracao.json"
    return local if local.exists() else CONFIGURACAO_OFICIAL


def janelas_de_treino(cfg: Configuracao, panel: pd.DataFrame, ate: int | None = None) -> list[JanelaWalkForward]:
    """Um bloco por ano, do início da avaliação até `ate` (padrão: o ano do último
    mês do painel -- assim o modelo do ano corrente também prevê meses além da
    janela de avaliação)."""
    datas = panel.index.get_level_values("data")
    inicio = cfg.treino["janela_avaliacao"][0]
    ultimo = ate or datas.max().year
    if ultimo < pd.Timestamp(inicio).year:
        raise ErroConfiguracao(f"--ate {ultimo} é anterior ao início da avaliação ({inicio})")
    return particao.gerar_janelas_walk_forward(datas, inicio, f"{ultimo}-12-31")


def gerar_modelos(cfg: Configuracao, panel: pd.DataFrame, sobrescrever: bool = False, ate: int | None = None) -> Path:
    """`adda train`: treina e salva os modelos por bloco anual das 4 configurações."""
    _proteger_oficiais(cfg)
    pasta = cfg.pasta_artefatos
    if (pasta / "modelos").exists() and not sobrescrever:
        raise ErroConfiguracao(f"{pasta.relative_to(pasta.parent.parent)}/modelos já existe; use --sobrescrever "
                               "(ou mude `nome` no YAML para treinar em outra pasta)")
    origem = origem_configuracao(cfg)
    configuracao = _ler_json(origem)
    protocolo = configuracao.get("protocolo")
    if not protocolo:
        raise ErroConfiguracao(f"{origem}: sem bloco `protocolo` (os artefatos exigem o protocolo v6)")
    features = consolidacao.montar_configuracoes(origem)
    alvo = runner.calcular_alvo(panel)
    verificar_janela_avaliacao(cfg, alvo)  # antes de gastar o treino
    janelas = janelas_de_treino(cfg, panel, ate)

    for nome, escolha in configuracao["modelos"].items():
        X = dados.montar_matriz_features(features[nome], panel)
        print(f"[train] {nome}: {escolha['modelo']} em {len(janelas)} blocos x {len(protocolo['sementes_previsao'])} sementes")
        modelos = persistencia.treinar_blocos(escolha["modelo"], escolha["params"], X, alvo, janelas, protocolo)
        shutil.rmtree(pasta / "modelos" / nome, ignore_errors=True)  # sem sobras de anos/modelos de um treino anterior
        persistencia.salvar(modelos, pasta / "modelos" / nome)

    _gravar_json(pasta / "configuracao.json", configuracao)
    _gravar_json(pasta / "features_aprovadas.json", features)
    manifesto = _manifesto(pasta)
    manifesto.update({
        "nome": cfg.pasta_artefatos.name,
        "modelos": {"criado_em": datetime.now().isoformat(timespec="seconds"), "hash_treino_dados": hash_treino_dados(cfg),
                    "blocos": [j.ano for j in janelas], "origem_configuracao": str(origem.relative_to(origem.parents[2])),
                    "por_configuracao": {n: e["modelo"] for n, e in configuracao["modelos"].items()}},
        "treino": cfg.treino, "dados": cfg.dados, "versoes": _versoes(),
    })
    _gravar_json(pasta / "manifesto.json", manifesto)
    return pasta


def gerar_regime(cfg: Configuracao, panel: pd.DataFrame, sobrescrever: bool = False) -> Path:
    """`adda regime`: ajusta e salva o SJM."""
    from regime import executar

    _proteger_oficiais(cfg)
    destino = cfg.pasta_artefatos / "regime" / "sjm.joblib"
    if destino.exists() and not sobrescrever:
        raise ErroConfiguracao(f"{destino} já existe; use --sobrescrever")
    artefato = executar.ajustar_para_artefato(panel)
    destino.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artefato, destino, compress=3)
    manifesto = _manifesto(cfg.pasta_artefatos)
    manifesto["regime"] = {"criado_em": datetime.now().isoformat(timespec="seconds"),
                           "hash_treino_dados": hash_treino_dados(cfg), "hiperparametros": artefato["hiperparametros"],
                           "colunas": artefato["colunas"], "fim_treino": artefato["fim_treino"]}
    manifesto.setdefault("nome", cfg.pasta_artefatos.name)
    _gravar_json(cfg.pasta_artefatos / "manifesto.json", manifesto)
    return destino


def carregar(cfg: Configuracao, exigir_regime: bool = True) -> Artefatos:
    """Carrega e confere os artefatos do YAML: existem, foram gerados com o mesmo
    `treino`/`dados` e cobrem os blocos pedidos."""
    pasta = cfg.pasta_artefatos
    manifesto = _manifesto(pasta)
    if "modelos" not in manifesto:
        raise ErroConfiguracao(f"não há modelos treinados em {pasta}; rode `uv run python -m adda train --config {cfg.caminho}`")
    esperado = hash_treino_dados(cfg)
    if manifesto["modelos"]["hash_treino_dados"] != esperado:
        raise ErroConfiguracao(
            f"os modelos em {pasta} foram treinados com outros `treino`/`dados` do YAML; "
            f"rode `uv run python -m adda train --config {cfg.caminho} --sobrescrever` (ou use outro `nome`)")
    sjm = None
    if exigir_regime:
        if "regime" not in manifesto:
            raise ErroConfiguracao(f"não há SJM em {pasta}; rode `uv run python -m adda regime --config {cfg.caminho}`")
        if manifesto["regime"]["hash_treino_dados"] != esperado:
            raise ErroConfiguracao(f"o SJM em {pasta} foi ajustado com outros `treino`/`dados`; "
                                   f"rode `uv run python -m adda regime --config {cfg.caminho} --sobrescrever`")
        sjm = joblib.load(pasta / "regime" / "sjm.joblib")
    configuracao = _ler_json(pasta / "configuracao.json")
    features = _ler_json(pasta / "features_aprovadas.json")
    modelos = {nome: persistencia.carregar(pasta / "modelos" / nome) for nome in configuracao["modelos"]}
    return Artefatos(pasta, manifesto, configuracao, features, modelos, sjm)


def prever(art: Artefatos, panel: pd.DataFrame, alvo: pd.Series, janelas: list[JanelaWalkForward],
           configs: list[str] | None = None, fim_avaliacao=None) -> dict[str, pd.Series]:
    """Previsões (ativo, data) de cada configuração nos meses das `janelas`, a
    partir dos modelos salvos (cada mês pelo ensemble do seu bloco anual).
    Meses depois de `fim_avaliacao` só exigem features (decisão em tempo real)."""
    previsoes = {}
    for nome in configs or list(art.configuracao["modelos"]):
        X = dados.montar_matriz_features(art.features[nome], panel)
        modelo = art.configuracao["modelos"][nome]["modelo"]
        previsoes[nome] = persistencia.prever_blocos(modelo, art.modelos[nome], X, alvo, janelas, fim_avaliacao)
    return previsoes


def verificar_janela_avaliacao(cfg: Configuracao, alvo: pd.Series) -> None:
    """A avaliação precisa do retorno do mês seguinte: não pode passar do último mês
    com alvo observado (meses depois disso só entram no allocate, em tempo real)."""
    com_alvo = alvo.dropna().index.get_level_values("data")
    ultimo = com_alvo.max() if len(com_alvo) else None
    fim = pd.Timestamp(cfg.treino["janela_avaliacao"][1])
    if ultimo is None or fim.to_period("M") > ultimo.to_period("M"):
        raise ErroConfiguracao(
            f"treino.janela_avaliacao termina em {fim:%Y-%m}, mas o último mês com retorno do mês seguinte é "
            f"{'nenhum' if ultimo is None else f'{ultimo:%Y-%m}'}; encurte a janela (se o último preço do painel for "
            "de um mês incompleto, pare mais um mês antes). Meses depois da avaliação podem ser alocados com `allocate`.")


def janelas_dos_meses(meses) -> list[JanelaWalkForward]:
    """Uma 'janela' por mês (para prever meses avulsos, como no allocate)."""
    return [JanelaWalkForward(ano=m.year, teste_inicio=m, teste_fim=m) for m in pd.DatetimeIndex(meses)]


def regime_por_mes(art: Artefatos, panel: pd.DataFrame) -> pd.Series:
    """Regime online de todos os meses com as entradas do SJM completas."""
    from regime import dados as dados_regime, sjm

    return sjm.regime_online(art.sjm, dados_regime.extrair_serie_mercado(panel))
