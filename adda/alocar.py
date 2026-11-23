"""`adda allocate --mes AAAA-MM`: a carteira de um mês a partir dos artefatos.

Convenção: o mês de decisão é a data de corte do painel -- usa os dados até o fim
do mês AAAA-MM e a carteira vale para o mês seguinte (é a mesma linha `AAAA-MM`
do backtest). Dentro da janela de avaliação o resultado é idêntico à linha do
backtest; depois dela (meses novos, após `update-data`), basta o mês ter
features e o modelo do ano estar treinado."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from adda import artefatos
from adda.configuracao import Configuracao, ErroConfiguracao
from alocacao import backtest as bl, covariancia
from alocacao.backtest import ResultadoMes
from modelagem import particao
from modelagem.particao import JanelaWalkForward


@dataclass
class Alocacao:
    mes: pd.Timestamp
    configuracao: str
    atual: ResultadoMes
    anterior: ResultadoMes | None
    mudancas: dict
    setores: pd.DataFrame  # setor x [carteira, benchmark]
    avisos: list[str]


def _mes(texto: str) -> pd.Timestamp:
    try:
        return pd.Timestamp(pd.Period(texto, freq="M").start_time)
    except (ValueError, TypeError) as erro:
        raise ErroConfiguracao(f"--mes {texto!r}: use o formato AAAA-MM (ex.: 2026-05)") from erro


def _janela(mes: pd.Timestamp, oficiais: dict[int, JanelaWalkForward], fim_avaliacao: pd.Timestamp) -> JanelaWalkForward:
    """Dentro da avaliação: a janela anual do backtest (a GRU depende do lote, ver
    persistencia.prever_blocos). Depois dela: só o próprio mês."""
    if mes <= fim_avaliacao and mes.year in oficiais:
        return oficiais[mes.year]
    return JanelaWalkForward(ano=mes.year, teste_inicio=mes, teste_fim=mes)


def mudancas(atual: pd.Series, anterior: pd.Series | None) -> dict:
    """Entradas, saídas, aumentos/reduções (pontos percentuais) e giro de uma perna."""
    if anterior is None:
        return {"entradas": [], "saidas": [], "aumentos": {}, "reducoes": {}, "giro": None}
    a = atual[atual > 1e-6]
    b = anterior[anterior > 1e-6]
    ativos = a.index.union(b.index)
    delta = a.reindex(ativos, fill_value=0.0) - b.reindex(ativos, fill_value=0.0)
    mantidos = a.index.intersection(b.index)
    return {
        "entradas": sorted(a.index.difference(b.index)),
        "saidas": sorted(b.index.difference(a.index)),
        "aumentos": delta[mantidos][delta[mantidos] > 1e-4].sort_values(ascending=False).round(6).to_dict(),
        "reducoes": delta[mantidos][delta[mantidos] < -1e-4].sort_values().round(6).to_dict(),
        "giro": float(delta.abs().sum() / 2),
    }


def exposicao_setorial(pesos: pd.Series, benchmark: pd.Series) -> pd.DataFrame:
    from data_extraction import config as data_config

    setor = {a.ticker: a.termo_setorial for a in data_config.carregar_universo()}
    tabela = pd.DataFrame({"carteira": pesos, "benchmark": benchmark}).fillna(0.0)
    tabela["setor"] = [setor.get(t, "sem setor") for t in tabela.index]
    agrupado = tabela.groupby("setor")[["carteira", "benchmark"]].sum()
    return agrupado[(agrupado > 1e-6).any(axis=1)].sort_values("carteira", ascending=False)


def calcular(cfg: Configuracao, mes: str, configuracao: str | None = None, sem_regime: bool = False,
             panel: pd.DataFrame | None = None) -> Alocacao:
    from adda import configuracao as cfg_mod
    from mega_brain import painel as painel_mod, runner
    from regime import dados as dados_regime

    cfg_mod.aplicar(cfg)
    panel = painel_mod.construir_painel() if panel is None else panel
    data = _mes(mes)
    config = configuracao or cfg.configuracao
    datas = panel.index.get_level_values("data")
    inicio, fim = (pd.Timestamp(d) for d in cfg.treino["janela_avaliacao"])
    if data > datas.max():
        raise ErroConfiguracao(f"{data:%Y-%m} está depois do último mês do painel ({datas.max():%Y-%m}); "
                               "atualize os dados (`adda update-data`) e aponte o YAML para os snapshots novos")
    if data < inicio:
        raise ErroConfiguracao(f"{data:%Y-%m} é anterior à janela de avaliação ({inicio:%Y-%m}); não há modelo treinado para esse mês")

    alvo = runner.calcular_alvo(panel)
    artefatos.verificar_janela_avaliacao(cfg, alvo)
    usar_regime = cfg.com_regime and not sem_regime
    art = artefatos.carregar(cfg, exigir_regime=usar_regime)
    if data.year not in art.modelos[config]:
        raise ErroConfiguracao(f"não há modelo de {config} para {data.year}; rode `uv run python -m adda train --config {cfg.caminho}` "
                               "(o padrão treina até o ano do último mês do painel)")
    ic = art.configuracao["modelos"][config].get("ic_validacao")
    if ic is None:
        raise ErroConfiguracao(f"a configuração {config} não tem `ic_validacao` (rode `adda select`)")
    oficiais = {j.ano: j for j in particao.gerar_janelas_walk_forward(datas, *cfg.treino["janela_avaliacao"])}
    anterior_mes = data - pd.DateOffset(months=1)
    meses = [data] + ([anterior_mes] if anterior_mes >= inicio and anterior_mes.year in art.modelos[config] else [])
    janelas = list({_janela(m, oficiais, fim) for m in meses})
    previsoes = artefatos.prever(art, panel, alvo, janelas, configs=[config], fim_avaliacao=fim)[config]

    regimes = artefatos.regime_por_mes(art, panel) if usar_regime else None
    avisos = []

    def regime_de(m):
        if regimes is None:
            return None
        if m not in regimes.index:
            faltam = dados_regime.entradas_faltando(panel, m)
            raise ErroConfiguracao(f"sem regime para {m:%Y-%m}: faltam no mês {', '.join(faltam)}; "
                                   "rode com --sem-regime (fator 1) ou atualize os dados")
        return int(regimes.loc[m])

    retorno = covariancia.retorno_realizado(panel, cfg.alocacao.volume_minimo)
    ibov = painel_mod.carregar_ibovespa()
    try:
        atual = bl.detalhar_mes(previsoes, panel, retorno, ibov, data, regime_de(data), ic, cfg.alocacao)
    except ValueError as erro:  # teto inviável no mês
        raise ErroConfiguracao(str(erro)) from erro
    anterior = None
    if len(meses) > 1:
        try:
            anterior = bl.detalhar_mes(previsoes, panel, retorno, ibov, anterior_mes, regime_de(anterior_mes), ic, cfg.alocacao)
        except (ErroConfiguracao, ValueError) as erro:
            avisos.append(f"mês anterior ({anterior_mes:%Y-%m}) não pôde ser calculado ({erro}); mudanças sem comparação")

    if regimes is None:
        avisos.append("sem modulação por regime (fator 1)" + (" -- pedido pelo usuário" if sem_regime else ""))
    if atual.contingencia:
        avisos.append(f"δ implícito saiu {atual.delta_implicito:.2f} (<= 0): usado o δ de contingência {atual.delta:.2f}".replace(".", ","))
    if ic is None or ic <= 0:
        avisos.append(f"IC de validação de {config} = {ic:+.4f} (<= 0): sem views -- carteira = referência de mercado (BL sem views)")
    if atual.excluidos_liquidez:
        avisos.append(f"fora por liquidez (volume abaixo de {cfg.alocacao.volume_minimo:,.0f}): {', '.join(atual.excluidos_liquidez)}")
    if atual.excluidos_historico:
        avisos.append(f"fora por histórico curto (< {cfg.alocacao.historico_minimo_meses} meses): {', '.join(atual.excluidos_historico)}")
    if data > fim:
        avisos.append(f"mês depois da janela de avaliação ({fim:%Y-%m}): previsões só com as features do mês (decisão em tempo real)")
    if data == datas.max():
        avisos.append("último mês do painel: confira se os dados do mês estão completos")
    return Alocacao(data, config, atual, anterior, mudancas(atual.pesos, None if anterior is None else anterior.pesos),
                    exposicao_setorial(atual.pesos, atual.pesos_mercado), avisos)


def _serie(s: pd.Series, casas: int = 6) -> dict:
    return {str(k): round(float(v), casas) for k, v in s.items()}


def para_json(a: Alocacao) -> dict:
    r = a.atual
    proximo = a.mes + pd.DateOffset(months=1)
    pesos = r.pesos[r.pesos > 1e-6].sort_values(ascending=False)
    return {
        "mes_decisao": f"{a.mes:%Y-%m}", "carteira_para": f"{proximo:%Y-%m}", "configuracao": a.configuracao,
        "regime": r.regime, "fator_regime": r.fator, "ic_validacao": r.ic, "delta": r.delta,
        "delta_implicito": r.delta_implicito, "contingencia": r.contingencia,
        "pesos": _serie(pesos), "benchmark": _serie(r.pesos_mercado.sort_values(ascending=False)),
        "views": _serie(r.views), "previsoes_modelo": _serie(r.previsoes),
        "mudancas": a.mudancas, "setores": {s: _serie(linha) for s, linha in a.setores.iterrows()},
        "excluidos_liquidez": r.excluidos_liquidez, "excluidos_historico": r.excluidos_historico, "avisos": a.avisos,
    }


def alocar(cfg: Configuracao, mes: str, configuracao: str | None = None, sem_regime: bool = False) -> dict:
    """Calcula, grava `carteira.json` e `relatorio.pdf` em saidas/<nome>/<AAAA-MM>/ e imprime o resumo."""
    from relatorio import mensal

    a = calcular(cfg, mes, configuracao, sem_regime)
    pasta = cfg.pasta_saidas / f"{a.mes:%Y-%m}"
    pasta.mkdir(parents=True, exist_ok=True)
    conteudo = para_json(a)
    (pasta / "carteira.json").write_text(json.dumps(conteudo, ensure_ascii=False, indent=2), encoding="utf-8")
    mensal.gerar_pdf(a, pasta / "relatorio.pdf")
    regime = {None: "não usado", 0: "calmo", 1: "estresse"}[a.atual.regime]
    print(f"{a.configuracao} | decisão {conteudo['mes_decisao']} -> carteira para {conteudo['carteira_para']} | regime: {regime}")
    for ativo, peso in list(conteudo["pesos"].items())[:15]:
        print(f"  {ativo:<8} {peso:7.2%}")
    for aviso in a.avisos:
        print(f"  aviso: {aviso}")
    return {"pasta": pasta, **conteudo}
