"""Dashboard: cálculos (adda/dashboard/dados.py), figuras e callbacks, sem navegador."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from adda import configuracao
from adda.dashboard import dados


def _metricas(acumulado: float) -> dict:
    return {"acumulado_bruto": acumulado, "acumulado_liquido": acumulado - 0.01, "sharpe_liquido": 0.1,
            "max_drawdown": -0.1, "turnover_medio": 0.2, "retorno_mensal": {"2022-01-01": 0.01, "2022-02-01": acumulado}}


def _documentos_sinteticos() -> dict:
    estrategias = {f"{c}_{r}_regime": _metricas(i / 10) for i, c in enumerate(["baseline", "combined"], 1) for r in ("com", "sem")}
    estrategias["combined_sem_regime"] = _metricas(0.99)
    base = {"mean_variance": {"min_risk": _metricas(0.3)}, "equal_weighted": _metricas(0.4),
            "ibovespa": _metricas(0.5) | {"acumulado_liquido": None, "sharpe_liquido": None, "turnover_medio": None}}
    holdout = {"estrategias": estrategias, **base}
    sem_views = {"estrategias": {"combined_com_regime": _metricas(0.6), "combined_sem_regime": _metricas(0.7)}}
    return {"calibradas": {"estrategias": estrategias, **base, "holdout_2025_2026": holdout},
            "sem_views": sem_views | base | {"holdout_2025_2026": {**sem_views, **base}}}


def test_linhas_tabela_seguem_o_regime_pedido():
    linhas = dados.linhas_tabela(_documentos_sinteticos(), com_regime=False)
    nomes = [linha["Estratégia"] for linha in linhas]
    assert nomes == ["BL Baseline", "BL Combined", "BL sem views", "Markowitz mínimo risco", "Pesos iguais", "Ibovespa"]
    assert linhas[1]["Acum. bruto"] == "+99,0%"  # combined_sem_regime, não o com regime
    assert linhas[2]["Acum. bruto"] == "+70,0%"
    assert linhas[-1]["Acum. líquido"] == "—"


def test_series_usam_os_mesmos_nomes_da_tabela():
    series = dados.series(_documentos_sinteticos(), com_regime=True)
    assert list(series) == ["BL Baseline", "BL Combined", "BL sem views", "Markowitz mínimo risco", "Pesos iguais", "Ibovespa"]
    assert series["BL Combined"].index[0] == pd.Timestamp("2022-01-01")


def test_configuracao_nao_oficial_calcula_em_memoria_sem_gravar(tmp_path, monkeypatch):
    import yaml

    from adda import backtest

    conteudo = yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8")) | {"nome": "dash_teste", "artefatos": "v6"}
    caminho = tmp_path / "meu.yaml"
    caminho.write_text(yaml.safe_dump(conteudo), encoding="utf-8")
    cfg = configuracao.carregar(caminho)
    chamadas = []
    monkeypatch.setattr(backtest, "rodar", lambda c, ctx: chamadas.append(c.nome) or {"calibradas": {"x": 1}, "_pesos": {}})
    assert dados.documentos(cfg, ctx=None) == {"calibradas": {"x": 1}}
    assert chamadas == ["dash_teste"] and not cfg.pasta_saidas.exists()


def _serie(valores):
    return pd.Series(valores, index=pd.date_range("2022-01-01", periods=len(valores), freq="MS"))


def test_acumulado_termina_no_produto_e_esconde_o_que_nao_e_destaque():
    from adda.dashboard import figuras

    fig = figuras.acumulado({"A": _serie([0.1, 0.1]), "B": _serie([0.0, -0.5])}, destaque=["A"])
    assert len(fig.data) == 2
    assert fig.data[0].y[-1] == pytest.approx(0.21) and fig.data[1].y[-1] == pytest.approx(-0.5)
    assert fig.data[0].visible is True and fig.data[1].visible == "legendonly"
    assert fig.layout.separators == ",."  # vírgula decimal, como no texto


def test_cor_do_destaque_nao_depende_da_posicao():
    from adda.dashboard import figuras

    fig = figuras.acumulado({"A": _serie([0.1]), "B": _serie([0.2])}, destaque=["B"])
    assert fig.data[1].line.color == figuras.PALETA[0] and fig.data[0].line.color != figuras.PALETA[0]


def test_drawdown_nunca_fica_positivo():
    from adda.dashboard import figuras

    fig = figuras.drawdown({"A": _serie([0.1, -0.2, 0.3, -0.1])})
    assert max(fig.data[0].y) <= 0 and min(fig.data[0].y) == pytest.approx(-0.2)


def test_pesos_mostra_so_os_maiores_da_carteira():
    from adda.dashboard import figuras

    ativos = [f"A{i:02d}" for i in range(30)]
    carteira = pd.Series(range(30, 0, -1), index=ativos, dtype=float) / 465
    fig = figuras.pesos(carteira, carteira[::-1], n=20)
    assert [len(t.y) for t in fig.data] == [20, 20]
    assert fig.data[0].y[-1] == "A00"  # barras horizontais: o maior fica no topo (último da lista)


def test_histograma_marca_o_original():
    from adda.dashboard import figuras

    fig = figuras.histograma(pd.Series([0.1, 0.2, 0.3]), original=0.25, titulo="x")
    assert len(fig.layout.shapes) == 1 and fig.layout.shapes[0].x0 == 0.25


# --- com painel e artefatos reais (~20 s para carregar) ----------------------

@pytest.fixture(scope="module")
def estado():
    return dados.carregar(configuracao.carregar(configuracao.CONFIG_OFICIAL))


def _iguais(obtido: dict, esperado: dict) -> None:
    for chave, valor in esperado.items():
        if chave == "retorno_mensal":
            assert obtido[chave].keys() == valor.keys()
            assert all(math.isclose(obtido[chave][k], v, abs_tol=1e-6) for k, v in valor.items())
        else:
            assert math.isclose(obtido[chave], valor, rel_tol=1e-9, abs_tol=1e-12), chave


@pytest.mark.reproducao
@pytest.mark.parametrize("com_regime", [True, False])
def test_simulacao_com_parametros_oficiais_reproduz_o_json(estado, com_regime):
    sufixo = "com_regime" if com_regime else "sem_regime"
    sim = dados.simular(estado, "combined", com_regime, g=2.0, teto=0.10, custo_bps=20)
    _iguais(sim["simulado"], estado.documentos["calibradas"]["estrategias"][f"combined_{sufixo}"])
    _iguais(sim["sem_views"], estado.documentos["sem_views"]["estrategias"][f"combined_{sufixo}"])


@pytest.mark.reproducao
def test_simulacao_repetida_vem_do_cache(estado):
    assert dados.simular(estado, "combined", True, 2.0, 0.10, 20) is dados.simular(estado, "combined", True, 2.0, 0.10, 20)


@pytest.mark.reproducao
def test_simulacao_com_teto_inviavel_avisa(estado):
    with pytest.raises(ValueError, match="não permite investir 100%"):
        dados.simular(estado, "combined", True, 2.0, 0.01, 20)


def test_linhas_da_ablacao_formatam_media_desvio_e_p():
    resumo = {
        "original": {"ic_medio": -0.0054, "acumulado_bruto": 0.465, "acumulado_liquido": 0.351, "sharpe_liquido": -0.2, "max_drawdown_liquido": -0.181},
        "variantes": {"por_ativo": {"n_sementes": 100, **{m: {"media": 0.46, "desvio": 0.083, "p_valor": 0.4554} for m in
                                                          ("ic_medio", "acumulado_bruto", "acumulado_liquido", "sharpe_liquido", "max_drawdown_liquido")}}},
        "regime": {"sem_regime": {"ic_medio": -0.0054, "acumulado_bruto": 0.348, "acumulado_liquido": 0.234, "sharpe_liquido": -0.29, "max_drawdown_liquido": -0.244}},
    }
    linhas = dados.linhas_ablacao(resumo)
    assert [linha["Versão"] for linha in linhas] == ["Original", "Atenção por ativo embaralhada (100 sementes)", "Sem regime"]
    assert linhas[1]["Acum. bruto"] == "46,0% ± 8,3% (p = 0,46)"
    assert linhas[2]["Acum. líquido"] == "23,4%"


def test_parser_do_dashboard_usa_a_porta_do_ambiente(monkeypatch):
    from adda import __main__ as cli

    assert cli.montar_parser().parse_args(["dashboard"]).port == 8050
    monkeypatch.setenv("PORT", "9123")
    args = cli.montar_parser().parse_args(["dashboard", "--host", "0.0.0.0"])
    assert (args.host, args.port) == ("0.0.0.0", 9123)


def test_yaml_sem_regime_desabilita_o_regime_nos_controles():
    from types import SimpleNamespace

    from adda.dashboard import app

    cfg = SimpleNamespace(com_regime=False)
    assert [o["disabled"] for o in app._opcoes_regime(cfg)] == [True, False]
    assert app._usa_regime(SimpleNamespace(cfg=cfg), "com") is False


def test_rotulos_de_periodo_vem_do_yaml():
    from types import SimpleNamespace

    from adda.dashboard import figuras

    cfg = SimpleNamespace(treino={"janela_avaliacao": ("2022-01-01", "2026-12-31"), "inicio_holdout": "2024-01-01"})
    assert dados.rotulos(cfg) == ("jan/2022–dez/2026", "2024–26")
    assert "2024–26 bruto" in dados.linhas_tabela(_documentos_sinteticos(), com_regime=True, subperiodo="2024–26")[0]
    qualidade = {"combined": {"janela_toda": {"ic_medio": 0.01}, "holdout_2025_2026": {"ic_medio": 0.02}}}
    assert [t.name for t in figuras.ic(qualidade, ("jan/2022–dez/2026", "2024–26")).data] == ["jan/2022–dez/2026", "2024–26"]


def test_erro_inesperado_vira_mensagem_e_nao_deixa_a_tela_antiga(monkeypatch):
    """Sem isso o Dash devolve 500 e mantém a carteira do mês anterior na tela, sem aviso."""
    from types import SimpleNamespace

    from adda import alocar
    from adda.dashboard import app

    def falha(*args, **kwargs):
        raise RuntimeError("OSQP falhou")

    monkeypatch.setattr(alocar, "calcular", falha)
    monkeypatch.setattr(dados, "simular", falha)
    estado = SimpleNamespace(cfg=SimpleNamespace(com_regime=True), cache={}, ctx=SimpleNamespace(panel=None))
    assert "OSQP falhou" in _textos(app.tela_carteira(estado, "2026-05", "combined", "com"))
    assert "OSQP falhou" in _textos(app.tela_simulacao(estado, 1, "combined", "com", 2.0, 10, 20))


def test_dashboard_nao_grava_cronometro(monkeypatch):
    """Nem pela CLI nem pelo WSGI o dashboard escreve em saidas/ ou no registro da pesquisa."""
    import importlib
    import os
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    from adda import __main__ as cli
    from adda.dashboard import app
    from relatorio import tempos

    monkeypatch.setattr(app, "criar_app", lambda cfg: SimpleNamespace(run=lambda **kw: None, server="servidor"))
    monkeypatch.setattr(app, "proteger", lambda server, senha: None)
    monkeypatch.setenv("ADDA_SENHA", "segredo")
    assert cli.main(["dashboard"]) == 0
    assert tempos.ARQUIVO == Path(os.devnull)
    monkeypatch.setattr(tempos, "ARQUIVO", Path("outro"))
    monkeypatch.delitem(sys.modules, "adda.dashboard.wsgi", raising=False)
    assert importlib.import_module("adda.dashboard.wsgi").server == "servidor"
    assert tempos.ARQUIVO == Path(os.devnull)


def _servidor_ok():
    from flask import Flask

    servidor = Flask(__name__)
    servidor.add_url_rule("/", "raiz", lambda: "ok")
    return servidor


def test_proteger_exige_usuario_e_senha():
    from adda.dashboard import app

    servidor = _servidor_ok()
    app.proteger(servidor, "çenha longa")
    cliente = servidor.test_client()
    sem = cliente.get("/")
    assert sem.status_code == 401 and sem.headers["WWW-Authenticate"].startswith("Basic")
    assert cliente.get("/", auth=("adda", "errada")).status_code == 401
    assert cliente.get("/", auth=("outro", "çenha longa")).status_code == 401
    assert cliente.get("/", auth=("adda", "çenha longa")).get_data(as_text=True) == "ok"


def test_wsgi_nao_sobe_sem_senha_e_protege_o_servidor(monkeypatch):
    import importlib
    import sys
    from types import SimpleNamespace

    from adda import configuracao
    from adda.dashboard import app

    carregou = []
    monkeypatch.setattr(configuracao, "carregar", lambda caminho: carregou.append(caminho))
    monkeypatch.setattr(app, "criar_app", lambda cfg: SimpleNamespace(server=_servidor_ok()))
    monkeypatch.delenv("ADDA_SENHA", raising=False)
    monkeypatch.delitem(sys.modules, "adda.dashboard.wsgi", raising=False)
    with pytest.raises(RuntimeError, match="ADDA_SENHA"):
        importlib.import_module("adda.dashboard.wsgi")
    assert carregou == []  # falha antes de carregar o painel

    monkeypatch.setenv("ADDA_SENHA", "segredo")
    monkeypatch.delitem(sys.modules, "adda.dashboard.wsgi", raising=False)
    cliente = importlib.import_module("adda.dashboard.wsgi").server.test_client()
    assert cliente.get("/").status_code == 401
    assert cliente.get("/", auth=("adda", "segredo")).status_code == 200


def test_porta_invalida_no_ambiente_so_afeta_o_dashboard(monkeypatch):
    from adda import __main__ as cli

    monkeypatch.setenv("PORT", "abc")
    assert cli.montar_parser().parse_args(["backtest"]).comando == "backtest"
    with pytest.raises(SystemExit):
        cli.montar_parser().parse_args(["dashboard"])


def _estado_falso(**alocacao):
    from types import SimpleNamespace

    from alocacao.parametros import ParametrosAlocacao

    cfg = SimpleNamespace(alocacao=ParametrosAlocacao(**alocacao), configuracao="combined", com_regime=True)
    return SimpleNamespace(cfg=cfg, cache={}, ctx=SimpleNamespace(panel=None, art=SimpleNamespace(configuracao={"modelos": {"combined": {}}})))


def _componentes(arvore, tipo):
    if isinstance(arvore, (list, tuple)):
        return [c for item in arvore for c in _componentes(item, tipo)]
    achados = [arvore] if type(arvore).__name__ == tipo else []
    filhos = getattr(arvore, "children", None)
    return achados + (_componentes(filhos, tipo) if filhos is not None else [])


def test_sliders_comecam_exatamente_no_valor_do_yaml():
    from adda.dashboard import app

    sliders = {s.id: s for s in _componentes(app._aba_simulacao(_estado_falso(teto_por_ativo=0.125, g_regime=8.0,
                                                                              custo_por_perna=0.0012)), "Slider")}
    assert (sliders["sim-g"].value, sliders["sim-teto"].value, sliders["sim-custo"].value) == (8.0, 12.5, 12.0)
    assert all(s.min <= s.value <= s.max for s in sliders.values())


@pytest.mark.parametrize("yaml_com_regime, escolha, sem_regime", [(True, "sem", True), (True, "com", False),
                                                                   (False, "com", False), (False, "sem", False)])
def test_carteira_so_pede_sem_regime_quando_o_usuario_escolhe(monkeypatch, yaml_com_regime, escolha, sem_regime):
    """Com o YAML sem regime, o aviso não deve dizer que o usuário pediu para tirar o regime."""
    from adda import alocar
    from adda.dashboard import app

    pedidos = []
    monkeypatch.setattr(alocar, "calcular", lambda cfg, mes, **kw: pedidos.append(kw["sem_regime"]) or 1 / 0)
    estado = _estado_falso()
    estado.cfg.com_regime = yaml_com_regime
    app.tela_carteira(estado, "2026-05", "combined", escolha)
    assert pedidos == [sem_regime]


def _textos(componente) -> str:
    """Todo o texto de uma árvore de componentes Dash (para procurar mensagens)."""
    if isinstance(componente, (list, tuple)):
        return " ".join(_textos(c) for c in componente)
    if isinstance(componente, str):
        return componente
    return _textos(getattr(componente, "children", None) or "")


@pytest.mark.reproducao
def test_app_monta_as_tres_abas(estado):
    from adda.dashboard import app

    aplicativo = app.criar_app(estado.cfg, estado)
    abas = aplicativo.layout.children[1]
    assert [aba.value for aba in abas.children] == ["resultados", "carteira", "simulacao"]
    assert "BL Combined" in _textos(app.tela_resultados(estado, "com"))


@pytest.mark.reproducao
def test_carteira_do_dashboard_e_a_do_allocate(estado):
    from adda import alocar
    from adda.dashboard import app

    app.tela_carteira(estado, "2026-05", "combined", "com")
    esperado = alocar.calcular(estado.cfg, "2026-05", panel=estado.ctx.panel)
    pd.testing.assert_series_equal(estado.cache[("carteira", "2026-05", "combined", True)].atual.pesos, esperado.atual.pesos)


@pytest.mark.reproducao
def test_mes_sem_regime_vira_mensagem(estado):
    from adda.dashboard import app

    texto = _textos(app.tela_carteira(estado, "2026-07", "combined", "com"))
    assert "sem regime para 2026-07" in texto and "Sem regime" in texto


@pytest.mark.reproducao
def test_simulacao_mostra_instrucao_mensagem_ou_resultado(estado):
    from adda.dashboard import app

    assert "Simular" in _textos(app.tela_simulacao(estado, None, "combined", "com", 2.0, 10, 20))
    assert "não permite investir 100%" in _textos(app.tela_simulacao(estado, 1, "combined", "com", 2.0, 1, 20))
    assert "+49,5%" in _textos(app.tela_simulacao(estado, 1, "combined", "com", 2.0, 10, 20))


@pytest.mark.reproducao
def test_pdf_do_mes_para_download(estado):
    import base64

    from adda.dashboard import app

    arquivo = app.baixar_pdf(estado, 1, "2026-05", "combined", "com")
    assert arquivo["filename"] == "adda_2026-05_combined_com_regime.pdf"
    assert base64.b64decode(arquivo["content"])[:4] == b"%PDF"


@pytest.mark.reproducao
def test_oficial_usa_os_jsons_versionados_e_as_ablacoes(estado):
    assert estado.documentos["calibradas"]["estrategias"]["combined_com_regime"]["acumulado_bruto"] == pytest.approx(0.4948235336)
    assert len(estado.ablacoes["permutacoes"]["por_ativo"]) == 100 and len(estado.ablacoes["permutacoes"]["macro"]) == 100
    assert estado.ablacoes["resumo"]["original"]["acumulado_liquido"] == pytest.approx(0.3891883115)
