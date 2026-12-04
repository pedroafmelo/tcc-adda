"""Layout e callbacks do dashboard. Cada tela é uma função `tela_*(estado, ...)`
que devolve componentes -- testável sem navegador (tests/adda/test_dashboard.py)."""

from __future__ import annotations

import hmac
import tempfile
from pathlib import Path

import pandas as pd
from dash import Dash, Input, Output, State, dcc, html, no_update
from flask import Flask, Response, request

from adda import alocar
from adda.configuracao import Configuracao, ErroConfiguracao
from adda.dashboard import dados, figuras
from relatorio import tabelas

REGIMES = {None: "não usado", 0: "calmo", 1: "estresse"}
GRAFICO = {"displaylogo": False, "toImageButtonOptions": {"format": "png", "scale": 3}}  # PNG em alta para os prints
OPCOES_REGIME = [{"label": "Com regime", "value": "com"}, {"label": "Sem regime", "value": "sem"}]
METRICAS_SIM = [("acumulado_bruto", "Acum. bruto", tabelas.pct), ("acumulado_liquido", "Acum. líquido", tabelas.pct),
                ("sharpe_liquido", "Sharpe líq.", tabelas.num), ("max_drawdown", "Máx. drawdown", tabelas.pct),
                ("turnover_medio", "Giro médio", lambda v: tabelas.num(v, sinal=False))]


# --- peças --------------------------------------------------------------------

_mes_br = dados.mes_br


def _grafico(fig) -> dcc.Graph:
    return dcc.Graph(figure=fig, config=GRAFICO)


def _cartao(titulo: str, *conteudo, classe: str = "") -> html.Section:
    return html.Section(className=f"cartao {classe}".strip(), children=[html.H3(titulo), *conteudo])


def _tabela(linhas: list[dict], destaque=frozenset()) -> html.Table:
    colunas = list(linhas[0]) if linhas else []
    return html.Table(className="tabela", children=[
        html.Thead(html.Tr([html.Th(c) for c in colunas])),
        html.Tbody([html.Tr([html.Td(linha[c]) for c in colunas], className="destaque" if linha[colunas[0]] in destaque else "")
                    for linha in linhas]),
    ])


def _erro(texto: str) -> html.Div:
    return html.Div(className="erro", children=texto)


def _nota(texto: str) -> html.P:
    return html.P(className="nota", children=texto)


def _indicador(rotulo: str, valor: str) -> html.Div:
    return html.Div(className="indicador", children=[html.Span(rotulo, className="rotulo"), html.Strong(valor)])


def _campo(rotulo: str, controle, classe: str = "") -> html.Div:
    return html.Div(className=f"campo {classe}".strip(), children=[html.Label(rotulo), controle])


def _opcoes_regime(cfg: Configuracao) -> list[dict]:
    # YAML com regime desligado: só "sem" faz sentido
    return [o | {"disabled": o["value"] == "com" and not cfg.com_regime} for o in OPCOES_REGIME]


def _opcoes_config(estado: dados.Estado) -> list[dict]:
    modelos = estado.ctx.art.configuracao["modelos"]
    return [{"label": nome, "value": c} for c, nome in dados.NOMES.items() if c in modelos]


def _usa_regime(estado: dados.Estado, regime: str) -> bool:
    return regime == "com" and estado.cfg.com_regime


def _destaque(estado: dados.Estado) -> list[str]:
    return [f"BL {dados.NOMES[estado.cfg.configuracao]}", "BL sem views", "Ibovespa"]


# --- Resultados ---------------------------------------------------------------

def tela_resultados(estado: dados.Estado, regime: str) -> list:
    com = regime == "com"
    series = dados.series(estado.documentos, com)
    destaque = _destaque(estado)
    janela, sub = dados.rotulos(estado.cfg)
    custo = round(estado.cfg.alocacao.custo_por_perna * 10_000)
    return [
        _cartao("Carteiras",
                _nota(f"Janela de avaliação: {janela} (carteira formada no mês, retorno do mês seguinte). Líquido de "
                      f"{custo} bps por perna; Sharpe sobre o CDI; {sub} = subperíodo reportado à parte."),
                _tabela(dados.linhas_tabela(estado.documentos, com, sub), destaque=set(destaque))),
        html.Div(className="grade-2", children=[
            _cartao("Retorno acumulado (bruto)", _nota("Clique na legenda para mostrar ou esconder estratégias."),
                    _grafico(figuras.acumulado(series, destaque))),
            _cartao("Drawdown", _nota("Queda desde o último pico do retorno acumulado."), _grafico(figuras.drawdown(series, destaque))),
        ]),
    ]


def _qualidade(estado: dados.Estado) -> list:
    q = estado.documentos.get("calibradas", {}).get("qualidade_previsoes")
    if not q:
        return []
    return [_cartao("IC médio das previsões",
                    _nota("Correlação de Spearman entre a previsão e o retorno do mês seguinte, média mensal."),
                    _grafico(figuras.ic(q, dados.rotulos(estado.cfg))))]


def _ablacoes(estado: dados.Estado) -> list:
    if estado.ablacoes is None:
        return []
    resumo, permutacoes = estado.ablacoes["resumo"], estado.ablacoes["permutacoes"]
    original = resumo["original"]["acumulado_liquido"]
    return [_cartao(
        "Ablações (BL Combined com regime)",
        _nota("Permutações: média ± desvio em 100 sementes e p-valor empírico (k + 1)/(n + 1), em que k é o número de "
              "sementes com métrica ≥ a original e n o total de sementes."),
        _tabela(dados.linhas_ablacao(resumo), destaque={"Original"}),
        html.Div(className="grade-2", children=[
            _grafico(figuras.histograma(permutacoes["por_ativo"]["acumulado_liquido"], original,
                                        "Acum. líquido — atenção por ativo embaralhada")),
            _grafico(figuras.histograma(permutacoes["macro"]["acumulado_liquido"], original,
                                        "Acum. líquido — atenção macro embaralhada")),
        ]),
    )]


def _aba_resultados(estado: dados.Estado) -> list:
    return [
        html.Div(className="controles", children=[
            _campo("Regime", dcc.RadioItems(id="res-regime", options=OPCOES_REGIME,
                                            value="com" if estado.cfg.com_regime else "sem", inline=True, className="radio")),
        ]),
        dcc.Loading(html.Div(id="res-conteudo"), type="dot", color=figuras.PALETA[0]),
        *_qualidade(estado),
        *_ablacoes(estado),
    ]


# --- Carteira do mês ----------------------------------------------------------

def _alocacao(estado: dados.Estado, mes: str, config: str, com_regime: bool) -> alocar.Alocacao:
    chave = ("carteira", mes, config, com_regime)
    if chave not in estado.cache:
        # "sem regime" só é pedido do usuário quando o YAML usa regime (senão o aviso diria o contrário)
        estado.cache[chave] = alocar.calcular(estado.cfg, mes, configuracao=config,
                                              sem_regime=estado.cfg.com_regime and not com_regime, panel=estado.ctx.panel)
    return estado.cache[chave]


def _lista_pp(variacoes: dict) -> str:
    return ", ".join(f"{ativo} ({tabelas.num(100 * v, 2)} p.p.)" for ativo, v in variacoes.items()) or "—"


def tela_carteira(estado: dados.Estado, mes: str, config: str, regime: str) -> list:
    try:
        a = _alocacao(estado, mes, config, _usa_regime(estado, regime))
    except (ErroConfiguracao, ValueError) as erro:
        dica = " No dashboard: escolha “Sem regime”." if "--sem-regime" in str(erro) else ""
        return [_erro(f"Não foi possível calcular a carteira: {erro}.{dica}")]
    except Exception as erro:  # sem isto o Dash mantém a carteira do mês anterior na tela, sem aviso
        return [_erro(f"Erro inesperado ao calcular a carteira: {type(erro).__name__}: {erro}")]
    r, giro = a.atual, a.mudancas["giro"]
    regime_txt = REGIMES[r.regime].capitalize() + ("" if r.regime is None else f" (fator {tabelas.num(r.fator, 1, sinal=False)})")
    mudancas = html.Dl(className="mudancas", children=[
        html.Dt("Entradas"), html.Dd(", ".join(a.mudancas["entradas"]) or "—"),
        html.Dt("Saídas"), html.Dd(", ".join(a.mudancas["saidas"]) or "—"),
        html.Dt("Aumentos"), html.Dd(_lista_pp(a.mudancas["aumentos"])),
        html.Dt("Reduções"), html.Dd(_lista_pp(a.mudancas["reducoes"])),
    ])
    return [
        html.Div(className="indicadores", children=[
            _indicador("Decisão", f"{_mes_br(a.mes)} → carteira de {_mes_br(a.mes + pd.DateOffset(months=1))}"),
            _indicador("Regime", regime_txt),
            _indicador("δ (aversão a risco)", tabelas.num(r.delta, 2, sinal=False) + (" · contingência" if r.contingencia else "")),
            _indicador("Ativos na carteira", str(int((r.pesos > 1e-6).sum()))),
            _indicador("Giro contra o mês anterior", "—" if giro is None else tabelas.pct(giro).lstrip("+")),
        ]),
        html.Div(className="grade-2", children=[
            _cartao("Pesos: ADDA × Ibovespa (20 maiores)", _grafico(figuras.pesos(r.pesos, r.pesos_mercado))),
            _cartao("Exposição setorial", _grafico(figuras.setores(a.setores))),
        ]),
        _cartao("Mudanças contra o mês anterior", mudancas),
        *([_cartao("Avisos", html.Ul([html.Li(aviso) for aviso in a.avisos]), classe="avisos")] if a.avisos else []),
    ]


def baixar_pdf(estado: dados.Estado, cliques, mes: str, config: str, regime: str):
    if not cliques:
        return no_update
    com = _usa_regime(estado, regime)
    try:
        a = _alocacao(estado, mes, config, com)
    except Exception:
        return no_update  # a tela já mostra o erro
    from relatorio import mensal

    with tempfile.TemporaryDirectory() as pasta:  # não grava nada no repositório
        conteudo = mensal.gerar_pdf(a, Path(pasta) / "relatorio.pdf").read_bytes()
    return dcc.send_bytes(conteudo, f"adda_{mes}_{config}_{'com' if com else 'sem'}_regime.pdf")


def _aba_carteira(estado: dados.Estado) -> list:
    datas = estado.ctx.panel.index.get_level_values("data").unique().sort_values()
    inicio, fim = (pd.Timestamp(d) for d in estado.cfg.treino["janela_avaliacao"])
    meses = [{"label": _mes_br(d), "value": f"{d:%Y-%m}"} for d in datas[datas >= inicio]][::-1]
    return [
        html.Div(className="controles", children=[
            _campo("Mês de decisão", dcc.Dropdown(id="cart-mes", options=meses, value=f"{fim:%Y-%m}", clearable=False)),
            _campo("Configuração", dcc.Dropdown(id="cart-config", options=_opcoes_config(estado), value=estado.cfg.configuracao,
                                                clearable=False)),
            _campo("Regime", dcc.RadioItems(id="cart-regime", options=_opcoes_regime(estado.cfg),
                                            value="com" if estado.cfg.com_regime else "sem", inline=True, className="radio")),
            html.Button("Baixar PDF", id="cart-pdf", className="botao secundario"),
            dcc.Download(id="cart-download"),
        ]),
        _nota("Mês de decisão: usa os dados até o fim do mês; a carteira vale para o mês seguinte. "
              "Dentro da janela de avaliação, é a mesma carteira do backtest."),
        dcc.Loading(html.Div(id="cart-conteudo"), type="dot", color=figuras.PALETA[0]),
    ]


# --- Simulação ----------------------------------------------------------------

def tela_simulacao(estado: dados.Estado, cliques, config: str, regime: str, g: float, teto_pct: float, custo_bps: float) -> list:
    if not cliques:
        return [_nota("Ajuste os parâmetros e clique em Simular (cerca de 5 s; combinações repetidas voltam na hora).")]
    com = _usa_regime(estado, regime)
    try:
        sim = dados.simular(estado, config, com, float(g), teto_pct / 100, custo_bps)
    except ValueError as erro:
        return [_erro(f"Parâmetros inviáveis: {erro}")]
    except Exception as erro:  # idem: não deixar a simulação anterior na tela
        return [_erro(f"Erro inesperado na simulação: {type(erro).__name__}: {erro}")]
    referencia = f"{estado.cfg.nome} ({'oficial' if estado.cfg.oficial else 'YAML'})"
    oficial = estado.documentos.get("calibradas", {}).get("estrategias", {}).get(f"{config}_{'com' if com else 'sem'}_regime")
    base = estado.documentos.get("calibradas") or estado.documentos.get("sem_views") or {}
    colunas = {referencia: oficial, "Simulado": sim["simulado"], "Sem views (simulado)": sim["sem_views"]}
    colunas = {nome: m for nome, m in colunas.items() if m is not None}
    linhas = [{"Métrica": rotulo} | {nome: fmt(m[chave]) for nome, m in colunas.items()} for chave, rotulo, fmt in METRICAS_SIM]
    nome = dados.NOMES[config]
    curvas = {f"BL {nome} — {referencia}": oficial, f"BL {nome} — simulado": sim["simulado"],
              "BL sem views — simulado": sim["sem_views"], "Ibovespa": base.get("ibovespa")}
    series = {rotulo: dados.serie(m) for rotulo, m in curvas.items() if m is not None}
    return [
        _cartao(f"BL {nome} {'com' if com else 'sem'} regime: g = {tabelas.num(float(g), 2, sinal=False)}, "
                f"teto = {float(teto_pct):g}%, custo = {float(custo_bps):g} bps".replace(".", ","), _tabela(linhas)),
        _cartao("Retorno acumulado (bruto)", _grafico(figuras.acumulado(series))),
    ]


def _aba_simulacao(estado: dados.Estado) -> list:
    p = estado.cfg.alocacao

    def slider(id_, minimo, maximo, passo, valor, marcas):
        # começa exatamente no valor do YAML (a faixa se estende se preciso), para "Simular" sem mexer
        # reproduzir a coluna do YAML; o Slider do Dash 4 já mostra o valor numa caixa: sem tooltip
        valor = round(valor, 6)  # tira ruído de ponto flutuante (0,0012 × 10.000)
        return dcc.Slider(id=id_, min=min(minimo, valor), max=max(maximo, valor), step=passo, value=valor, marks=marcas)

    return [
        html.Div(className="controles", children=[
            _campo("Configuração", dcc.Dropdown(id="sim-config", options=_opcoes_config(estado), value=estado.cfg.configuracao,
                                                clearable=False)),
            _campo("Regime", dcc.RadioItems(id="sim-regime", options=_opcoes_regime(estado.cfg),
                                            value="com" if estado.cfg.com_regime else "sem", inline=True, className="radio")),
        ]),
        html.Div(className="controles sliders", children=[
            _campo("Fator de regime g (estresse)", slider("sim-g", 1, 6, 0.05, p.g_regime, {i: str(i) for i in range(1, 7)}), "largo"),
            _campo("Teto por ativo (%)", slider("sim-teto", 3, 30, 0.5, 100 * p.teto_por_ativo,
                                                {v: f"{v}%" for v in (3, 10, 20, 30)}), "largo"),
            _campo("Custo por perna (bps)", slider("sim-custo", 0, 100, 1, p.custo_por_perna * 10_000,
                                                   {v: str(v) for v in range(0, 101, 20)}), "largo"),
            html.Button("Simular", id="sim-botao", className="botao"),
        ]),
        _nota("Refaz só o Black-Litterman na janela de avaliação, com os mesmos modelos e previsões. g multiplica a incerteza "
              "das views e a aversão a risco no regime de estresse; o custo só muda o retorno líquido. τ não aparece: com "
              "Ω = τ·diag(Σ), ele se cancela no posterior e não altera os pesos."),
        dcc.Loading(html.Div(id="sim-conteudo"), type="dot", color=figuras.PALETA[0]),
    ]


# --- app ----------------------------------------------------------------------

def _layout(estado: dados.Estado) -> html.Div:
    cfg = estado.cfg

    def aba(rotulo, valor, filhos):
        return dcc.Tab(label=rotulo, value=valor, className="aba", selected_className="aba--ativa",
                       children=html.Div(className="conteudo", children=filhos))

    return html.Div(className="pagina", children=[
        html.Header(className="topo", children=[
            html.Div([html.H1("ADDA"), html.P("Alternative Driven Dynamic Allocation · Black-Litterman com views de atenção "
                                              "do investidor e regime de mercado", className="subtitulo")]),
            html.Span(f"configuração {cfg.nome}" + (" · oficial" if cfg.oficial else ""), className="selo"),
        ]),
        dcc.Tabs(id="abas", value="resultados", className="abas", children=[
            aba("Resultados", "resultados", _aba_resultados(estado)),
            aba("Carteira do mês", "carteira", _aba_carteira(estado)),
            aba("Simulação", "simulacao", _aba_simulacao(estado)),
        ]),
        html.Footer(className="rodape", children="Dados: Economatica (licenciada), Google Trends via SerpApi, BCB/IBGE, "
                                                  "Yahoo Finance (VIX) e Fatores Brasil. Uso acadêmico; não é recomendação de investimento."),
    ])


def criar_app(cfg: Configuracao, estado: dados.Estado | None = None) -> Dash:
    """App pronto para `app.run(...)` ou para um servidor WSGI (`app.server`)."""
    estado = estado or dados.carregar(cfg)
    app = Dash(__name__, title="ADDA", assets_folder=str(Path(__file__).parent / "assets"))
    app.layout = _layout(estado)
    app.callback(Output("res-conteudo", "children"), Input("res-regime", "value"))(
        lambda regime: tela_resultados(estado, regime))
    app.callback(Output("cart-conteudo", "children"),
                 Input("cart-mes", "value"), Input("cart-config", "value"), Input("cart-regime", "value"))(
        lambda *a: tela_carteira(estado, *a))
    app.callback(Output("cart-download", "data"), Input("cart-pdf", "n_clicks"),
                 State("cart-mes", "value"), State("cart-config", "value"), State("cart-regime", "value"),
                 prevent_initial_call=True)(lambda *a: baixar_pdf(estado, *a))
    app.callback(Output("sim-conteudo", "children"), Input("sim-botao", "n_clicks"),
                 State("sim-config", "value"), State("sim-regime", "value"), State("sim-g", "value"),
                 State("sim-teto", "value"), State("sim-custo", "value"))(lambda *a: tela_simulacao(estado, *a))
    return app


USUARIO = "adda"


def proteger(server: Flask, senha: str) -> None:
    """Exige usuário `adda` e a senha em toda rota (páginas, callbacks, PDF) via HTTP Basic.
    Só faz sentido atrás de HTTPS (o Railway já serve assim)."""

    def _exigir():
        auth = request.authorization
        usuario_ok = hmac.compare_digest((auth and auth.username or "").encode(), USUARIO.encode())
        senha_ok = hmac.compare_digest((auth and auth.password or "").encode(), senha.encode())
        if not (usuario_ok and senha_ok):
            return Response("Senha necessária.", 401, {"WWW-Authenticate": 'Basic realm="ADDA", charset="UTF-8"'})
        return None

    server.before_request(_exigir)
