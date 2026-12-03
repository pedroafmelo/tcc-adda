"""`adda backtest`: reproduz os resultados do artigo a partir dos artefatos, na
janela de avaliação do YAML, e escreve JSONs, tabelas (.md e .tex) e figuras.

Os dois JSONs têm a mesma estrutura do `run_backtest.py` da pesquisa:
`comparacao_run_backtest.json` (views calibradas) e `comparacao_sem_views.json`
(BL sem views = referência). Com `config/v7.yaml` (oficial) eles são iguais aos de
`alocacao/resultados/versoes/v7_*` (tests/test_reproducao_v7.py); com `config/v6.yaml`, aos de `v6_*`.

Registros (o YAML escolhe quais rodam em `avaliacao`): para uma estratégia nova
(ex.: o BL otimizando mínimo risco), escreva uma função `fn(ctx) -> {chave:
pesos (data x ativo)}` e registre em ESTRATEGIAS com a seção do JSON onde ela
entra; tabelas e figuras seguem o mesmo padrão em TABELAS e FIGURAS."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Callable

import pandas as pd

from adda import artefatos
from adda.configuracao import Configuracao
from alocacao import backtest as bl, backtest_alternativos, covariancia, executar_comparacao
from modelagem import avaliacao, particao

CONFIGS = ["baseline", "structured", "dspy", "combined"]
SECOES_UNICAS = ("equal_weighted", "ibovespa")  # uma carteira só: métricas direto na seção


@dataclass
class Contexto:
    cfg: Configuracao
    panel: pd.DataFrame
    art: artefatos.Artefatos
    alvo: pd.Series
    previsoes: dict[str, pd.Series]
    regime: pd.Series  # regime online do SJM persistido, por mês
    retorno_futuro: pd.Series
    cdi_mensal: pd.Series
    datas: pd.DatetimeIndex


@dataclass(frozen=True)
class Estrategia:
    secao: str  # seção do JSON: estrategias | mean_variance | equal_weighted | ibovespa
    documento: str  # calibradas | sem_views | ambos
    pesos: Callable[[Contexto], dict[str, pd.DataFrame]] | None  # None = benchmark sem pesos (Ibovespa)


def _regime_fn(ctx: Contexto):
    def regime(data):
        if data not in ctx.regime.index:
            raise KeyError(f"sem regime para {data:%Y-%m} (faltam entradas do SJM no mês)")
        return int(ctx.regime.loc[data])
    return regime


def _ics(ctx: Contexto, views: str) -> dict[str, float]:
    # "nenhuma": IC 0 -> views_calibradas não gera view (BL = prior de equilíbrio)
    return {n: (m["ic_validacao"] if views == "calibradas" else 0.0) for n, m in ctx.art.configuracao["modelos"].items()}


def _bl(ctx: Contexto, views: str) -> dict[str, pd.DataFrame]:
    ics, pesos = _ics(ctx, views), {}
    for config in CONFIGS:
        previsoes = ctx.previsoes[config] if views == "calibradas" else None
        for com_regime in (True, False):
            pesos[f"{config}_{'com_regime' if com_regime else 'sem_regime'}"] = bl.run_backtest(
                previsoes, ctx.panel, com_regime, ic=ics[config], params=ctx.cfg.alocacao,
                regime_fn=_regime_fn(ctx), datas=ctx.datas)
    return pesos


def _mv(ctx: Contexto, tipo: str) -> dict[str, pd.DataFrame]:
    return {tipo: backtest_alternativos.run_alternativos_bt(tipo, ctx.panel, ctx.cfg.alocacao, ctx.datas)}


def _ew(ctx: Contexto) -> dict[str, pd.DataFrame]:
    return {"equal_weighted": backtest_alternativos.run_ew_bt(ctx.panel, ctx.cfg.alocacao, ctx.datas)}


ESTRATEGIAS: dict[str, Estrategia] = {
    "bl": Estrategia("estrategias", "calibradas", partial(_bl, views="calibradas")),
    "bl_sem_views": Estrategia("estrategias", "sem_views", partial(_bl, views="nenhuma")),
    "min_risk": Estrategia("mean_variance", "ambos", partial(_mv, tipo="min_risk")),
    "max_ret": Estrategia("mean_variance", "ambos", partial(_mv, tipo="max_ret")),
    "max_sharpe": Estrategia("mean_variance", "ambos", partial(_mv, tipo="max_sharpe")),
    "equal_weighted": Estrategia("equal_weighted", "ambos", _ew),
    "ibovespa": Estrategia("ibovespa", "ambos", None),
}


def preparar(cfg: Configuracao, panel: pd.DataFrame | None = None) -> Contexto:
    """Monta o painel (com os snapshots do YAML), carrega e confere os artefatos e
    gera as previsões da janela de avaliação a partir dos modelos salvos."""
    from adda import configuracao
    from mega_brain import painel as painel_mod, runner

    configuracao.aplicar(cfg)
    panel = painel_mod.construir_painel() if panel is None else panel
    alvo = runner.calcular_alvo(panel)
    artefatos.verificar_janela_avaliacao(cfg, alvo)
    art = artefatos.carregar(cfg)
    janela = cfg.treino["janela_avaliacao"]
    # mesmas janelas (e lotes) do caminho oficial -- ver persistencia.prever_blocos
    janelas = particao.gerar_janelas_walk_forward(panel.index.get_level_values("data"), *janela)
    previsoes = artefatos.prever(art, panel, alvo, janelas)
    return Contexto(cfg, panel, art, alvo, previsoes, artefatos.regime_por_mes(art, panel),
                    covariancia.retorno_futuro_bruto(panel), panel["cdi"].groupby(level="data").first() / 100,
                    pd.date_range(*janela, freq="MS"))


def _qualidade(ctx: Contexto) -> dict:
    inicio = ctx.cfg.treino["inicio_holdout"]
    qualidade = {}
    for config, prev in ctx.previsoes.items():
        datas = prev.index.get_level_values("data")
        qualidade[config] = {}
        for nome, recorte in (("janela_toda", prev), ("holdout_2025_2026", prev[datas >= inicio])):
            r = avaliacao.avaliar_previsoes(recorte, ctx.alvo)
            qualidade[config][nome] = {"ic_medio": float(r.ic_medio), "ic_std": float(r.ic_std), "sharpe_ls": float(r.sharpe)}
    return qualidade


def rodar(cfg: Configuracao, ctx: Contexto | None = None) -> dict[str, dict]:
    """Calcula as estratégias do YAML e devolve {"calibradas": doc, "sem_views": doc}
    (só os documentos que tiverem estratégias)."""
    ctx = ctx or preparar(cfg)
    custo, inicio = cfg.alocacao.custo_por_perna, cfg.treino["inicio_holdout"]
    janela = cfg.treino["janela_avaliacao"]
    metricas = partial(executar_comparacao._metricas, retorno_futuro=ctx.retorno_futuro, cdi_mensal=ctx.cdi_mensal, custo_bps=custo)
    pesos_por_nome: dict[str, dict[str, pd.DataFrame]] = {}
    documentos = {"calibradas": {}, "sem_views": {}}
    holdouts = {"calibradas": {}, "sem_views": {}}

    for nome in cfg.avaliacao["estrategias"]:
        estrategia = ESTRATEGIAS[nome]
        alvos = ["calibradas", "sem_views"] if estrategia.documento == "ambos" else [estrategia.documento]
        if estrategia.pesos is None:  # Ibovespa
            cheio = executar_comparacao._metricas_ibovespa(ctx.panel, ctx.cdi_mensal, janela=janela)
            parcial = executar_comparacao._metricas_ibovespa(ctx.panel, ctx.cdi_mensal, inicio, janela=janela)
            resultados = {nome: (cheio, parcial)}
        else:
            pesos_por_nome[nome] = estrategia.pesos(ctx)
            resultados = {chave: (metricas(pesos), metricas(pesos, inicio=inicio)) for chave, pesos in pesos_por_nome[nome].items()}
            for chave, (m, _) in resultados.items():
                print(f"[{nome}] {chave}: sharpe={m['sharpe_bruto']:+.2f} acum={m['acumulado_bruto']:+.2%} turnover={m['turnover_medio']:.2f}")
        for doc in alvos:
            for chave, (cheio, parcial) in resultados.items():
                if estrategia.secao in SECOES_UNICAS:
                    documentos[doc][estrategia.secao], holdouts[doc][estrategia.secao] = cheio, parcial
                else:
                    documentos[doc].setdefault(estrategia.secao, {})[chave] = cheio
                    holdouts[doc].setdefault(estrategia.secao, {})[chave] = parcial

    saida = {}
    modelos = ctx.art.configuracao["modelos"]
    for doc, views in (("calibradas", "calibradas"), ("sem_views", "nenhuma")):
        corpo = documentos[doc]
        if "estrategias" not in corpo:
            continue
        ordenado = {secao: corpo[secao] for secao in ("estrategias", "ibovespa", "mean_variance", "equal_weighted") if secao in corpo}
        ordenado |= {secao: valor for secao, valor in corpo.items() if secao not in ordenado}
        ordenado["versao"] = {"views": views, "modelos": "vencedor", "ic_validacao": _ics(ctx, views),
                              "modelo_por_config": {n: m["modelo"] for n, m in modelos.items()}}
        ordenado["melhor_estrategia"] = max(corpo["estrategias"], key=lambda k: corpo["estrategias"][k]["sharpe_bruto"])
        ordenado["qualidade_previsoes"] = _qualidade(ctx) if views == "calibradas" else {}
        ordenado["holdout_2025_2026"] = {"inicio": inicio, **holdouts[doc]}
        saida[doc] = ordenado
    saida["_pesos"] = pesos_por_nome
    return saida


def pesos_longos(pesos_por_nome: dict[str, dict[str, pd.DataFrame]]) -> pd.DataFrame:
    """Pesos positivos de todas as carteiras (estrategia, data, ativo, peso). O BL sem
    views tem as mesmas chaves do BL com views: ganha o sufixo `_sem_views`."""
    longos = [
        pesos.stack().rename("peso").reset_index().set_axis(["data", "ativo", "peso"], axis=1)
        .assign(estrategia=chave + ("_sem_views" if nome == "bl_sem_views" else ""))
        for nome, grupo in pesos_por_nome.items() for chave, pesos in grupo.items()
    ]
    if not longos:
        return pd.DataFrame(columns=["estrategia", "data", "ativo", "peso"])
    tabela = pd.concat(longos)
    return tabela[tabela["peso"] > 0][["estrategia", "data", "ativo", "peso"]]


def escrever(cfg: Configuracao, resultado: dict, ctx: Contexto, destino: Path | None = None) -> Path:
    """Grava JSONs, pesos, tabelas e figuras em `saidas/<nome>/backtest/`."""
    from relatorio import figuras, tabelas

    destino = destino or cfg.pasta_saidas / "backtest"
    destino.mkdir(parents=True, exist_ok=True)
    for doc, arquivo in (("calibradas", "comparacao_run_backtest.json"), ("sem_views", "comparacao_sem_views.json")):
        if doc in resultado:
            with open(destino / arquivo, "w", encoding="utf-8") as f:
                json.dump(resultado[doc], f, ensure_ascii=False, indent=2, default=str)
    tabela = pesos_longos(resultado["_pesos"])
    if not tabela.empty:
        tabela.to_csv(destino / "pesos.csv", index=False)
    for nome in cfg.avaliacao["tabelas"]:
        TABELAS[nome](resultado, ctx, destino / "tabelas")
    for nome in cfg.avaliacao["figuras"]:
        FIGURAS[nome](resultado, ctx, destino / "figuras")
    return destino


def _tabela_configuracao(resultado, ctx, pasta):
    from relatorio import tabelas

    linhas = [[c, m["modelo"], ", ".join(f"{k}={v}" for k, v in m["params"].items()), tabelas.num(m["ic_validacao"], 4)]
              for c, m in ctx.art.configuracao["modelos"].items()]
    tabelas.escrever("configuracao", ["Configuração", "Modelo", "Hiperparâmetros", "IC de validação"], linhas, pasta)


def _tabela_qualidade(resultado, ctx, pasta):
    from relatorio import tabelas

    if "calibradas" not in resultado:
        return
    q = resultado["calibradas"]["qualidade_previsoes"]
    linhas = [[c, tabelas.num(v["janela_toda"]["ic_medio"], 4), tabelas.num(v["holdout_2025_2026"]["ic_medio"], 4)] for c, v in q.items()]
    tabelas.escrever("qualidade_previsoes", ["Configuração", "IC médio (janela toda)", "IC médio (holdout)"], linhas, pasta)


def _tabela_carteiras(resultado, ctx, pasta):
    from relatorio import tabelas

    linhas = []
    for doc, rotulo in (("calibradas", "BL {}"), ("sem_views", "BL sem views ({})")):
        if doc not in resultado:
            continue
        estrategias, holdout = resultado[doc]["estrategias"], resultado[doc]["holdout_2025_2026"]["estrategias"]
        chaves = estrategias if doc == "calibradas" else [k for k in estrategias if k.startswith("combined_")]
        for chave in chaves:
            linhas.append(tabelas.linha_carteira(rotulo.format(chave.replace("_", " ")), estrategias[chave], holdout[chave]))
    base = resultado.get("calibradas") or resultado.get("sem_views")
    if base:
        for tipo, m in base.get("mean_variance", {}).items():
            linhas.append(tabelas.linha_carteira(f"Média-variância {tipo}", m, base["holdout_2025_2026"]["mean_variance"][tipo]))
        for secao, rotulo in (("equal_weighted", "Pesos iguais"), ("ibovespa", "Ibovespa")):
            if secao in base:
                linhas.append(tabelas.linha_carteira(rotulo, base[secao], base["holdout_2025_2026"][secao]))
    tabelas.escrever("carteiras", ["Estratégia", "Acum. bruto", "Acum. líquido", "Sharpe líq.", "Máx. drawdown", "Turnover",
                                   "Holdout bruto"], linhas, pasta)


TABELAS: dict[str, Callable] = {
    "configuracao": _tabela_configuracao,
    "qualidade_previsoes": _tabela_qualidade,
    "carteiras": _tabela_carteiras,
}


def _series_principais(resultado) -> dict[str, pd.Series]:
    """Retorno mensal das carteiras de destaque das figuras."""
    series = {}
    if "calibradas" in resultado:
        for chave in ("combined_com_regime", "baseline_com_regime"):
            if chave in resultado["calibradas"]["estrategias"]:
                series[f"BL {chave.split('_')[0].capitalize()}"] = resultado["calibradas"]["estrategias"][chave]["retorno_mensal"]
    if "sem_views" in resultado:
        series["BL sem views"] = resultado["sem_views"]["estrategias"]["combined_com_regime"]["retorno_mensal"]
    base = resultado.get("calibradas") or resultado.get("sem_views") or {}
    if "ibovespa" in base:
        series["Ibovespa"] = base["ibovespa"]["retorno_mensal"]
    return {nome: pd.Series(v, dtype=float).rename(index=pd.Timestamp) for nome, v in series.items()}


def _figura_acumulado(resultado, ctx, pasta):
    from relatorio import figuras

    figuras.retorno_acumulado(_series_principais(resultado), pasta / "retorno_acumulado")


def _figura_drawdown(resultado, ctx, pasta):
    from relatorio import figuras

    figuras.drawdown(_series_principais(resultado), pasta / "drawdown")


def _figura_pesos(resultado, ctx, pasta):
    from relatorio import figuras

    pesos = resultado["_pesos"].get("bl", {}).get(f"{ctx.cfg.configuracao}_{'com' if ctx.cfg.com_regime else 'sem'}_regime")
    if pesos is not None:
        figuras.pesos_top(pesos, pasta / "pesos_top10")


FIGURAS: dict[str, Callable] = {
    "retorno_acumulado": _figura_acumulado,
    "drawdown": _figura_drawdown,
    "pesos_top10": _figura_pesos,
}
