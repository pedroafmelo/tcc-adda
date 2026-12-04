"""Carrega e valida o YAML de configuração do ADDA (`config/v7.yaml` é o oficial).

Travas: valores absurdos (negativos, zero onde não pode, fora da faixa, janelas
que vazariam o futuro, arquivos de dados inexistentes) viram `ErroConfiguracao`
com o campo, o valor e a faixa aceita -- nada é corrigido em silêncio. Todos os
problemas do arquivo são listados de uma vez."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

from alocacao.parametros import ParametrosAlocacao

RAIZ = Path(__file__).resolve().parent.parent
CONFIG_OFICIAL = RAIZ / "config" / "v7.yaml"
CONFIG_V6 = RAIZ / "config" / "v6.yaml"  # congelada; a única que pode gerar artefatos/v6 (os modelos da v7)
DATA_RAW = RAIZ / "data" / "raw"
CONFIGURACOES = ("baseline", "structured", "dspy", "combined")

# campo -> (mínimo, inclui mínimo?, máximo, inclui máximo?, descrição da faixa)
FAIXAS = {
    "tau": (0, False, 1, True, "(0, 1]"),
    "g_regime": (1, True, 10, True, "[1, 10]"),
    "teto_por_ativo": (0, False, 1, True, "(0, 1]"),
    "custo_por_perna": (0, True, 0.05, False, "[0, 0,05)"),
    "volume_minimo": (0, True, float("inf"), False, ">= 0"),
    "delta_contingencia": (0, False, float("inf"), False, "> 0"),
    "historico_minimo_meses": (12, True, float("inf"), False, ">= 12 (janela mínima do Ledoit-Wolf)"),
}
VOLATILIDADES_VIEWS = ("total", "residual")
JANELAS = ("janela_descoberta", "janela_selecao", "janela_avaliacao")


class ErroConfiguracao(ValueError):
    """Configuração inválida ou incompatível com os artefatos."""


@dataclass(frozen=True)
class Configuracao:
    nome: str
    alocacao: ParametrosAlocacao
    configuracao: str  # configuração usada pelo allocate
    com_regime: bool
    treino: dict  # janelas como tuplas (início, fim) de str; inicio_holdout e fim_treino_sjm como str
    dados: dict
    avaliacao: dict
    caminho: Path
    artefatos: str = ""  # conjunto de modelos usado (padrão: o próprio `nome`)

    @property
    def pasta_artefatos(self) -> Path:
        return RAIZ / "artefatos" / (self.artefatos or self.nome)

    @property
    def oficial(self) -> bool:
        return self.caminho.resolve() == CONFIG_OFICIAL.resolve()

    @property
    def pasta_saidas(self) -> Path:
        return RAIZ / "saidas" / self.nome


def carregar(caminho: Path | str = CONFIG_OFICIAL) -> Configuracao:
    caminho = Path(caminho)
    if not caminho.exists():
        raise ErroConfiguracao(f"arquivo de configuração não encontrado: {caminho}")
    try:
        bruto = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as erro:
        raise ErroConfiguracao(f"{caminho}: YAML inválido ({erro})") from erro

    erros: list[str] = []
    for bloco in ("nome", "alocacao", "treino", "dados", "avaliacao"):
        if bloco not in bruto:
            erros.append(f"falta o bloco/campo `{bloco}`")
    if erros:
        raise ErroConfiguracao(_mensagem(caminho, erros))

    nome = str(bruto["nome"])
    artefatos = str(bruto.get("artefatos") or nome)
    for campo, valor in (("nome", nome), ("artefatos", artefatos)):
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", valor):  # sem '.', '..' nem nome oculto
            erros.append(f"{campo} = {valor!r}: use só letras, números, '_', '.' ou '-', sem começar com '.' (vira nome de pasta)")

    alocacao, configuracao, com_regime = _validar_alocacao(bruto["alocacao"] or {}, erros)
    treino = _validar_treino(bruto["treino"] or {}, erros)
    dados = _validar_dados(bruto["dados"] or {}, erros)
    avaliacao = _validar_avaliacao(bruto["avaliacao"] or {}, erros)
    if erros:
        raise ErroConfiguracao(_mensagem(caminho, erros))
    return Configuracao(nome, alocacao, configuracao, com_regime, treino, dados, avaliacao, caminho, artefatos)


def _mensagem(caminho: Path, erros: list[str]) -> str:
    return f"configuração inválida em {caminho}:\n" + "\n".join(f"  - {e}" for e in erros)


def _validar_alocacao(bloco: dict, erros: list[str]) -> tuple[ParametrosAlocacao | None, str, bool]:
    valores = {}
    for campo, (minimo, inclui_min, maximo, inclui_max, faixa) in FAIXAS.items():
        if campo not in bloco:
            erros.append(f"alocacao.{campo}: campo obrigatório (faixa {faixa})")
            continue
        valor = bloco[campo]
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
            erros.append(f"alocacao.{campo} = {valor!r}: precisa ser um número finito (faixa {faixa})")
            continue
        abaixo = valor < minimo or (valor == minimo and not inclui_min)
        acima = valor > maximo or (valor == maximo and not inclui_max)
        if abaixo or acima:
            erros.append(f"alocacao.{campo} = {valor}: fora da faixa {faixa}")
            continue
        valores[campo] = valor
    if "historico_minimo_meses" in valores and valores["historico_minimo_meses"] != int(valores["historico_minimo_meses"]):
        erros.append(f"alocacao.historico_minimo_meses = {valores['historico_minimo_meses']}: precisa ser inteiro")
    configuracao = bloco.get("configuracao")
    if configuracao not in CONFIGURACOES:
        erros.append(f"alocacao.configuracao = {configuracao!r}: use uma de {', '.join(CONFIGURACOES)}")
    com_regime = bloco.get("com_regime")
    if not isinstance(com_regime, bool):
        erros.append(f"alocacao.com_regime = {com_regime!r}: use true ou false")
    volatilidade = bloco.get("volatilidade_views", "total")  # opcional: YAMLs antigos seguem valendo
    if volatilidade not in VOLATILIDADES_VIEWS:
        erros.append(f"alocacao.volatilidade_views = {volatilidade!r}: use {' ou '.join(VOLATILIDADES_VIEWS)}")
    if len(valores) < len(FAIXAS) or volatilidade not in VOLATILIDADES_VIEWS:
        return None, configuracao, bool(com_regime)
    valores["historico_minimo_meses"] = int(valores["historico_minimo_meses"])
    return ParametrosAlocacao(**valores, volatilidade_views=volatilidade), configuracao, com_regime


def _data(valor, campo: str, erros: list[str]) -> pd.Timestamp | None:
    try:
        return pd.Timestamp(str(valor))
    except (ValueError, TypeError):
        erros.append(f"treino.{campo} = {valor!r}: data inválida (use AAAA-MM-DD)")
        return None


def _validar_treino(bloco: dict, erros: list[str]) -> dict:
    treino, datas = {}, {}
    for campo in JANELAS:
        valor = bloco.get(campo)
        if not isinstance(valor, (list, tuple)) or len(valor) != 2:
            erros.append(f"treino.{campo} = {valor!r}: use [início, fim]")
            continue
        inicio, fim = _data(valor[0], campo, erros), _data(valor[1], campo, erros)
        if inicio is None or fim is None:
            continue
        if inicio >= fim:
            erros.append(f"treino.{campo} = {list(valor)}: o início precisa ser antes do fim")
            continue
        treino[campo] = (str(valor[0]), str(valor[1]))
        datas[campo] = (inicio, fim)
    for campo in ("inicio_holdout", "fim_treino_sjm"):
        if campo not in bloco:
            erros.append(f"treino.{campo}: campo obrigatório")
            continue
        data = _data(bloco[campo], campo, erros)
        if data is not None:
            treino[campo] = str(bloco[campo])
            datas[campo] = data

    avaliacao = datas.get("janela_avaliacao")
    if avaliacao is None:
        return treino
    inicio_aval, fim_aval = avaliacao
    for campo in ("janela_descoberta", "janela_selecao"):  # senão a escolha veria o período avaliado
        if campo in datas and datas[campo][1] >= inicio_aval:
            erros.append(f"treino.{campo} termina em {treino[campo][1]}, depois do início da avaliação "
                         f"({treino['janela_avaliacao'][0]}): vazaria informação do futuro")
    if "fim_treino_sjm" in datas and datas["fim_treino_sjm"] >= inicio_aval:
        erros.append(f"treino.fim_treino_sjm = {treino['fim_treino_sjm']}: precisa ser antes do início da avaliação")
    if "inicio_holdout" in datas and not inicio_aval <= datas["inicio_holdout"] <= fim_aval:
        erros.append(f"treino.inicio_holdout = {treino['inicio_holdout']}: precisa estar dentro da janela de avaliação")
    return treino


def caminhos_dados(dados: dict) -> dict[str, Path]:
    """Arquivo (ou pasta) que cada snapshot do bloco `dados` aponta."""
    return {
        "economatica": DATA_RAW / str(dados.get("economatica")),
        "trends": DATA_RAW / "trends" / str(dados.get("trends")),
        "macro": DATA_RAW / "macro" / f"cdi_{dados.get('macro')}.parquet",
        "vix": DATA_RAW / "vix" / str(dados.get("vix")),
        "fatores": DATA_RAW / "fatores" / str(dados.get("fatores")),
        "universo": RAIZ / str(dados.get("universo")),
    }


ARQUIVOS_ECONOMATICA = ("preco_volume", "ibovespa", "fundamentos", "composicao_ibov")  # o que o painel lê
SERIES_MACRO = ("cdi", "selic_diaria", "selic_meta", "usd_brl_ptax", "ipca", "igpm")


def _validar_dados(bloco: dict, erros: list[str]) -> dict:
    dados = {}
    for campo, caminho in caminhos_dados(bloco).items():
        if campo not in bloco:
            erros.append(f"dados.{campo}: campo obrigatório")
            continue
        if campo == "economatica":
            exigidos = [caminho / f"{nome}.parquet" for nome in ARQUIVOS_ECONOMATICA]
        elif campo == "macro":
            exigidos = [DATA_RAW / "macro" / f"{nome}_{bloco[campo]}.parquet" for nome in SERIES_MACRO]
        else:
            exigidos = [caminho]
        faltando = [str(a.relative_to(RAIZ)) for a in exigidos if not a.exists()]
        if faltando:
            erros.append(f"dados.{campo} = {bloco[campo]!r}: não encontrei {', '.join(faltando)}")
            continue
        dados[campo] = str(bloco[campo])
    return dados


def _validar_avaliacao(bloco: dict, erros: list[str]) -> dict:
    from adda import backtest  # adiado: o registro puxa a esteira inteira

    registros = {"estrategias": backtest.ESTRATEGIAS, "tabelas": backtest.TABELAS, "figuras": backtest.FIGURAS}
    avaliacao = {}
    for campo, registro in registros.items():
        nomes = bloco.get(campo) or []
        desconhecidos = [n for n in nomes if n not in registro]
        if desconhecidos:
            erros.append(f"avaliacao.{campo}: {desconhecidos} não existe(m); opções: {', '.join(registro)}")
        avaliacao[campo] = list(nomes)
    return avaliacao


def arquivos_dados(dados: dict) -> list[Path]:
    """Todos os arquivos que o bloco `dados` faz a esteira ler."""
    caminhos = caminhos_dados(dados)
    return [
        *sorted(caminhos["economatica"].glob("*.parquet")),
        caminhos["trends"], caminhos["vix"], caminhos["fatores"], caminhos["universo"],
        *sorted((DATA_RAW / "macro").glob(f"*_{dados['macro']}.parquet")),
    ]


def hash_treino_dados(cfg: Configuracao) -> str:
    """Identifica com o que os artefatos foram treinados: mudou `treino` ou o
    CONTEÚDO dos dados (não só o nome -- um arquivo sobrescrito no lugar também
    conta), os modelos salvos não valem mais."""
    treino = {k: v for k, v in cfg.treino.items() if k != "inicio_holdout"}  # holdout só recorta o relatório
    canonico = json.dumps({"treino": treino, "dados": cfg.dados}, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(canonico.encode("utf-8"))
    for arquivo in arquivos_dados(cfg.dados):
        digest.update(str(arquivo.relative_to(RAIZ)).encode("utf-8"))
        digest.update(arquivo.read_bytes())
    return digest.hexdigest()


def aplicar(cfg: Configuracao) -> None:
    """Faz a esteira usar os snapshots e as janelas do YAML (só em processos da CLI)."""
    from mega_brain import painel

    painel.fixar_snapshots(cfg.dados)
    aplicar_janelas(cfg)


def aplicar_janelas(cfg: Configuracao) -> None:
    """Atualiza as constantes de janela da esteira. Módulos que copiaram a janela
    do painel no import (`from mega_brain.painel import JANELA_DESCOBERTA`) são
    corrigidos se já estiverem carregados; os importados depois copiam o valor
    novo do painel. Com o YAML oficial os valores são os mesmos de sempre."""
    from mega_brain import painel
    from modelagem import tuning
    from regime import sjm

    descoberta = tuple(cfg.treino["janela_descoberta"])
    avaliacao = tuple(cfg.treino["janela_avaliacao"])
    painel.JANELA_DESCOBERTA = descoberta
    painel.JANELA_AVALIACAO = avaliacao
    for nome in ("mega_brain.runner", "mega_brain.validation", "mega_brain.dspy_pipeline"):
        if nome in sys.modules:
            sys.modules[nome].JANELA_DESCOBERTA = descoberta
    tuning.JANELA_TUNING = tuple(cfg.treino["janela_selecao"])
    sjm.FIM_TREINO = cfg.treino["fim_treino_sjm"]
    sjm.INICIO_AVALIACAO = avaliacao[0]
    sjm.FIM_AVALIACAO = str(pd.Timestamp(avaliacao[1]).to_period("M").to_timestamp().date())
