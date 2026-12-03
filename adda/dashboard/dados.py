"""O que o dashboard mostra, sem nada de interface: resultados do backtest,
ablações e a simulação do BL com outros parâmetros de alocação. Nenhum cálculo
novo -- só as funções da CLI e da pesquisa."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from functools import partial

import pandas as pd

from adda import backtest
from adda.configuracao import RAIZ, Configuracao
from alocacao import backtest as bl, executar_comparacao
from relatorio import tabelas

OFICIAIS = {
    "calibradas": RAIZ / "alocacao/resultados/versoes/v7_rede_calibrada/comparacao_run_backtest.json",
    "sem_views": RAIZ / "alocacao/resultados/versoes/v7_sem_views_referencia/comparacao_run_backtest.json",
}
ABLACOES = RAIZ / "analises/ablacao/resultados"
NOMES = {"baseline": "Baseline", "structured": "Structured", "dspy": "DSPy", "combined": "Combined"}
NOMES_MV = {"min_risk": "Markowitz mínimo risco", "max_ret": "Markowitz máximo retorno", "max_sharpe": "Markowitz máximo Sharpe"}
COLUNAS = ["Estratégia", "Acum. bruto", "Acum. líquido", "Sharpe líq.", "Máx. drawdown", "Giro"]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def mes_br(data) -> str:
    data = pd.Timestamp(data)
    return f"{MESES[data.month - 1]}/{data.year}"


def rotulos(cfg) -> tuple[str, str]:
    """Rótulos da janela de avaliação e do subperíodo (desde `inicio_holdout`), do YAML."""
    inicio, fim = cfg.treino["janela_avaliacao"]
    sub = pd.Timestamp(cfg.treino["inicio_holdout"])
    return f"{mes_br(inicio)}–{mes_br(fim)}", f"{sub.year}–{pd.Timestamp(fim).year % 100:02d}"


@dataclass
class Estado:
    cfg: Configuracao
    ctx: backtest.Contexto
    documentos: dict
    ablacoes: dict | None
    cache: dict = field(default_factory=dict)


def documentos(cfg: Configuracao, ctx: backtest.Contexto | None) -> dict:
    """Oficial: os JSONs versionados (iguais ao `backtest`, ver test_reproducao_v7).
    Outra configuração: calcula em memória -- `saidas/` podia estar desatualizada
    em relação ao YAML."""
    if cfg.oficial:
        return {doc: json.loads(caminho.read_text(encoding="utf-8")) for doc, caminho in OFICIAIS.items()}
    resultado = backtest.rodar(cfg, ctx)
    return {doc: json.loads(json.dumps(resultado[doc], default=str)) for doc in ("calibradas", "sem_views") if doc in resultado}


def ablacoes(cfg: Configuracao) -> dict | None:
    """Ablações só existem para a configuração oficial (analises/ablacao/resultados)."""
    if not cfg.oficial:
        return None
    resumo = json.loads((ABLACOES / "resumo.json").read_text(encoding="utf-8"))
    permutacoes = {variante: pd.read_json(ABLACOES / f"trends_{variante}.jsonl", lines=True) for variante in ("por_ativo", "macro")}
    return {"resumo": resumo, "permutacoes": permutacoes}


def carregar(cfg: Configuracao) -> Estado:
    ctx = backtest.preparar(cfg)
    return Estado(cfg, ctx, documentos(cfg, ctx), ablacoes(cfg))


def _estrategias(docs: dict, com_regime: bool) -> list[tuple[str, dict, dict | None]]:
    """(nome, métricas, métricas de 2025–26) na ordem da tabela do artigo."""
    sufixo = "com_regime" if com_regime else "sem_regime"
    linhas = []
    calibradas, sem_views = docs.get("calibradas", {}), docs.get("sem_views", {})
    for config, nome in NOMES.items():
        if f"{config}_{sufixo}" in calibradas.get("estrategias", {}):
            linhas.append((f"BL {nome}", calibradas["estrategias"][f"{config}_{sufixo}"],
                           calibradas["holdout_2025_2026"]["estrategias"][f"{config}_{sufixo}"]))
    if f"combined_{sufixo}" in sem_views.get("estrategias", {}):
        linhas.append(("BL sem views", sem_views["estrategias"][f"combined_{sufixo}"],
                       sem_views["holdout_2025_2026"]["estrategias"][f"combined_{sufixo}"]))
    base = calibradas or sem_views
    for tipo, m in base.get("mean_variance", {}).items():
        linhas.append((NOMES_MV.get(tipo, tipo), m, base["holdout_2025_2026"]["mean_variance"][tipo]))
    for secao, nome in (("equal_weighted", "Pesos iguais"), ("ibovespa", "Ibovespa")):
        if secao in base:
            linhas.append((nome, base[secao], base["holdout_2025_2026"][secao]))
    return linhas


def linhas_tabela(docs: dict, com_regime: bool, subperiodo: str = "2025–26") -> list[dict]:
    colunas = COLUNAS + [f"{subperiodo} bruto"]
    return [dict(zip(colunas, tabelas.linha_carteira(nome, m, h))) for nome, m, h in _estrategias(docs, com_regime)]


def serie(metricas: dict) -> pd.Series:
    """Retorno mensal bruto de uma estratégia (`retorno_mensal` do JSON)."""
    return pd.Series(metricas["retorno_mensal"], dtype=float).rename(index=pd.Timestamp)


def series(docs: dict, com_regime: bool) -> dict[str, pd.Series]:
    """Retorno mensal bruto de cada estratégia (mesmos nomes da tabela)."""
    return {nome: serie(m) for nome, m, _ in _estrategias(docs, com_regime)}


METRICAS_ABLACAO = {"ic_medio": ("IC médio", 4, False), "acumulado_bruto": ("Acum. bruto", 1, True),
                    "acumulado_liquido": ("Acum. líquido", 1, True), "sharpe_liquido": ("Sharpe líq.", 2, False),
                    "max_drawdown_liquido": ("Máx. drawdown líq.", 1, True)}


def _fmt(valor: float, casas: int, percentual: bool) -> str:
    return tabelas.num(100 * valor if percentual else valor, casas, sinal=False) + ("%" if percentual else "")


def linhas_ablacao(resumo: dict) -> list[dict]:
    """Tabela das ablações: original, permutações (média ± desvio, p) e variantes do regime."""
    def fixa(versao: str, m: dict) -> dict:
        return {"Versão": versao} | {rotulo: _fmt(m[chave], casas, pct) for chave, (rotulo, casas, pct) in METRICAS_ABLACAO.items()}

    linhas = [fixa("Original", resumo["original"])]
    for variante, rotulo in (("por_ativo", "Atenção por ativo embaralhada"), ("macro", "Atenção macro embaralhada")):
        v = resumo.get("variantes", {}).get(variante)
        if v:
            linhas.append({"Versão": f"{rotulo} ({v['n_sementes']} sementes)"} | {
                nome: f"{_fmt(v[chave]['media'], casas, pct)} ± {_fmt(v[chave]['desvio'], casas, pct)} "
                      f"(p = {tabelas.num(v[chave]['p_valor'], 2, sinal=False)})"
                for chave, (nome, casas, pct) in METRICAS_ABLACAO.items()})
    for chave, rotulo in (("regime_sem_crise", 'Regime sem atenção a "crise"'), ("sem_regime", "Sem regime")):
        if chave in resumo.get("regime", {}):
            linhas.append(fixa(rotulo, resumo["regime"][chave]))
    return linhas


def simular(estado: Estado, config: str, com_regime: bool, g: float, teto: float, custo_bps: float) -> dict:
    """BL com views e BL sem views na janela de avaliação com outros g, teto e custo
    (o custo só muda o líquido; a volatilidade das views é a do YAML). Teto inviável
    em algum mês: ValueError."""
    chave = (config, com_regime, g, teto, custo_bps)
    if chave in estado.cache:
        return estado.cache[chave]
    ctx = estado.ctx
    params = replace(estado.cfg.alocacao, g_regime=g, teto_por_ativo=teto, custo_por_perna=custo_bps / 10_000)
    comum = dict(panel_df=ctx.panel, com_regime=com_regime, params=params, regime_fn=backtest._regime_fn(ctx), datas=ctx.datas)
    ic = ctx.art.configuracao["modelos"][config]["ic_validacao"]
    metricas = partial(executar_comparacao._metricas, retorno_futuro=ctx.retorno_futuro, cdi_mensal=ctx.cdi_mensal,
                       custo_bps=params.custo_por_perna)
    resultado = {
        "simulado": metricas(bl.run_backtest(ctx.previsoes[config], ic=ic, **comum)),
        "sem_views": metricas(bl.run_backtest(None, ic=0.0, **comum)),
    }
    estado.cache[chave] = resultado
    return resultado
