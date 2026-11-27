"""Descrição do regime (SJM) para o texto (2026-11-23).

1. Grade de λ com κ² = 4 (persistência média, separação e trocas), refeita só no treino
   (mar/2010–dez/2021) e conferida contra regime/resultados_v2/grid_search.csv.
2. Ibovespa e S&P 500 por estado: retorno médio mensal e volatilidade mensal no mesmo mês do
   rótulo (descreve o estado) e no mês seguinte (o que a carteira formada com o rótulo
   enfrenta), no treino e na avaliação, com o número de meses. No treino, com o rótulo do
   ajuste e com o online; na avaliação, só o online (o oficial). Mais a correlação da
   variação mensal do VIX com o retorno de cada índice no mesmo mês.
3. Figura: Ibovespa (base 100) de 2010 a mai/2026 com o fundo pelo regime online oficial e
   a linha do início da avaliação; e a mesma com o S&P 500.
4. Figura em painéis: o mesmo para outras configurações do SJM (λ ∈ {1, 2, 5, 10} com
   κ² = 4 e κ² ∈ {2, 8} com λ = 5). Só análise: nenhuma escolha muda por causa dela.

O regime do mês t usa os dados até o fim de t (IPCA de t − 1, já defasado no painel) e
modula a carteira formada no fim de t, que rende em t + 1. Antes de 2022 o rótulo online é
dentro da amostra (o modelo foi ajustado com 2010–2021); a partir de jan/2022, fora.
S&P 500 (^GSPC, em dólar, fechamento do último pregão do mês) baixado do yfinance e guardado
em `sp500_mensal.csv`. Uso (da raiz): uv run python -m analises.regime_descricao.rodar"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from adda import artefatos, configuracao  # noqa: E402
from data_extraction import vix  # noqa: E402
from mega_brain import painel  # noqa: E402
from regime import dados, sjm  # noqa: E402
from relatorio import estilo_tcc, tabelas  # noqa: E402

AQUI = Path(__file__).resolve().parent
SP500 = AQUI / "sp500_mensal.csv"
OFICIAL = (5.0, 4.0)
CONFIGS_SJM = [(1.0, 4.0), (2.0, 4.0), (5.0, 4.0), (10.0, 4.0), (5.0, 2.0), (5.0, 8.0)]
CALMO, ESTRESSE = "#3aa76d", "#e34948"
INICIO_AVALIACAO = pd.Timestamp(sjm.INICIO_AVALIACAO)
FIM_TREINO = pd.Timestamp(sjm.FIM_TREINO)
FIM_AVALIACAO = pd.Timestamp(sjm.FIM_AVALIACAO)  # o rótulo de jun/2026 existe, mas fica fora da janela


def sp500_mensal() -> pd.Series:
    """Nível do S&P 500 no último pregão de cada mês (índice = início do mês)."""
    if not SP500.exists():
        diario = vix.coletar_vix("^GSPC").set_index("data")["close"]
        mensal = diario.groupby(diario.index.to_period("M").to_timestamp()).last()
        mensal.rename_axis("data").rename("sp500").to_csv(SP500)
    return pd.read_csv(SP500, index_col="data", parse_dates=True)["sp500"]


def _contexto() -> dict:
    cfg = configuracao.carregar()
    configuracao.aplicar(cfg)
    panel = painel.construir_painel()
    art = artefatos.carregar(cfg)
    serie = dados.extrair_serie_mercado(panel)
    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"]
    oficial_online = artefatos.regime_por_mes(art, panel).loc[:FIM_AVALIACAO]
    ibov_futuro = painel.carregar_ibovespa()  # linha t = retorno de t + 1
    sp = sp500_mensal()
    sp_mes = sp.pct_change()
    retornos = pd.DataFrame({
        "ibov_mes": ibov_futuro.shift(1), "ibov_seguinte": ibov_futuro,
        "sp_mes": sp_mes, "sp_seguinte": sp_mes.shift(-1),
    }).reindex(serie.index).loc[:FIM_AVALIACAO]
    return dict(serie=serie, treino_proc=treino_proc, completo_proc=completo_proc, retorno_treino=retorno_treino,
                art=art, oficial_online=oficial_online, retornos=retornos, sp=sp)


def grade(ctx: dict) -> pd.DataFrame:
    tabela = sjm.escolher_hiperparametros(ctx["treino_proc"], ctx["retorno_treino"])
    salva = pd.read_csv(Path(sjm.__file__).parent / "resultados_v2" / "grid_search.csv")
    comparar = tabela.merge(salva, on=["jump_penalty", "max_feats"], suffixes=("", "_salva"))
    for coluna in ("persistencia_meses", "separacao", "n_transicoes"):
        assert np.allclose(comparar[coluna], comparar[f"{coluna}_salva"]), f"grade diferente da salva em {coluna}"
    k4 = tabela[tabela["max_feats"] == 4].sort_values("jump_penalty")
    linhas = [[tabelas.num(r.jump_penalty, 0, sinal=False) + (" (oficial)" if r.jump_penalty == OFICIAL[0] else ""),
               tabelas.num(r.persistencia_meses, 1, sinal=False), tabelas.num(r.separacao, 3, sinal=False),
               str(int(r.n_transicoes)), "sim" if r.valido else "não (< 3 meses)"] for r in k4.itertuples()]
    tabelas.escrever("grade_lambda_k4", ["λ", "Persistência média (meses)", "Separação", "Trocas de estado",
                                         "Válido"], linhas, AQUI / "tabelas")
    return k4


def _por_estado(retornos: pd.DataFrame, vix_nivel: pd.Series, rotulos: pd.Series) -> list[dict]:
    linhas = []
    for estado, nome in ((0, "calmo"), (1, "estresse")):
        meses = rotulos.index[rotulos == estado]
        r = retornos.loc[meses]
        linhas.append({"estado": nome, "meses": len(meses), "vix": vix_nivel.loc[meses].mean(),
                       **{f"{c}_media": r[c].mean() for c in r}, **{f"{c}_vol": r[c].std() for c in r}})
    return linhas


def por_estado(ctx: dict) -> pd.DataFrame:
    serie, online = ctx["serie"], ctx["oficial_online"]
    ajuste = pd.Series(np.asarray(ctx["art"].sjm["modelo"].labels_), index=ctx["treino_proc"].index)
    recortes = [
        ("Treino (mar/2010–dez/2021)", "rótulo do ajuste", ajuste),
        ("Treino (mar/2010–dez/2021)", "online", online.loc[:FIM_TREINO]),
        ("Avaliação (jan/2022–mai/2026)", "online", online.loc[INICIO_AVALIACAO:]),
    ]
    linhas = [{"periodo": p, "rotulo": r, **d} for p, r, rot in recortes
              for d in _por_estado(ctx["retornos"], serie["vix"], rot)]
    tabela = pd.DataFrame(linhas)
    fmt = lambda v: tabelas.num(100 * v, 2) + "%"  # noqa: E731
    vol = lambda v: tabelas.num(100 * v, 2, sinal=False) + "%"  # noqa: E731
    for indice, rotulo in (("ibov", "Ibovespa"), ("sp", "S&P 500 (US$)")):
        md = [[l["periodo"], l["rotulo"], l["estado"], str(l["meses"]), fmt(l[f"{indice}_mes_media"]), vol(l[f"{indice}_mes_vol"]),
               fmt(l[f"{indice}_seguinte_media"]), vol(l[f"{indice}_seguinte_vol"]), tabelas.num(l["vix"], 1, sinal=False)]
              for l in linhas]
        tabelas.escrever(f"por_estado_{indice}", ["Período", "Rótulo", "Estado", "Meses", f"{rotulo} no mês: média",
                                                  "vol.", "no mês seguinte: média", "vol.", "VIX médio"], md, AQUI / "tabelas")
    return tabela


def correlacao_vix(ctx: dict) -> pd.DataFrame:
    delta_vix = ctx["serie"]["vix"].diff()
    r = ctx["retornos"]
    linhas = []
    for nome, recorte in (("Treino (mar/2010–dez/2021)", slice(None, FIM_TREINO)),
                          ("Avaliação (jan/2022–mai/2026)", slice(INICIO_AVALIACAO, FIM_AVALIACAO))):
        linhas.append([nome, tabelas.num(delta_vix.loc[recorte].corr(r["ibov_mes"].loc[recorte]), 2),
                       tabelas.num(delta_vix.loc[recorte].corr(r["sp_mes"].loc[recorte]), 2)])
    tabelas.escrever("correlacao_vix", ["Período", "corr(ΔVIX, Ibovespa)", "corr(ΔVIX, S&P 500)"], linhas, AQUI / "tabelas")
    return pd.DataFrame(linhas)


def _nivel(retorno_mes: pd.Series) -> pd.Series:
    """Base 100 no fim do mês anterior ao primeiro; índice = fim de cada mês."""
    nivel = 100 * (1 + retorno_mes.fillna(0)).cumprod()
    nivel.index = nivel.index + pd.offsets.MonthEnd(0)
    return pd.concat([pd.Series([100.0], index=[nivel.index[0] - pd.offsets.MonthEnd(1)]), nivel])


def _pintar(ax, rotulos: pd.Series) -> None:
    for data, estado in rotulos.items():
        ax.axvspan(data, data + pd.offsets.MonthBegin(1), color=ESTRESSE if estado == 1 else CALMO,
                   alpha=0.22 if estado == 1 else 0.10, linewidth=0)
    ax.axvline(INICIO_AVALIACAO, color=estilo_tcc.TEXTO, linestyle="--", linewidth=0.9)


def _legenda(ax, linhas: list) -> None:
    extras = [Patch(color=CALMO, alpha=0.25, label="Calmo"), Patch(color=ESTRESSE, alpha=0.4, label="Estresse")]
    ax.legend(handles=linhas + extras, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=len(linhas) + 2)


def figura_regime(ctx: dict) -> None:
    estilo_tcc.aplicar_estilo()
    rotulos = ctx["oficial_online"]
    ibov = _nivel(ctx["retornos"]["ibov_mes"])
    sp = _nivel(ctx["retornos"]["sp_mes"])
    for nome, linhas in (("regime_ibovespa", [("Ibovespa", ibov, estilo_tcc.SERIES[0])]),
                         ("regime_ibovespa_sp500", [("Ibovespa (R$)", ibov, estilo_tcc.SERIES[0]),
                                                    ("S&P 500 (US$)", sp, estilo_tcc.SERIES[1])])):
        fig, ax = plt.subplots(figsize=(estilo_tcc.LARGURA_TEXTO, 3.0))
        _pintar(ax, rotulos)
        handles = [ax.plot(s.index, s.values, color=c, label=rotulo)[0] for rotulo, s, c in linhas]
        ax.set_xlim(ibov.index[0], ibov.index[-1])
        ax.set_ylabel("Base 100 (fev/2010)")
        ax.text(INICIO_AVALIACAO, ax.get_ylim()[1], " início da avaliação", va="top", ha="left", fontsize=7)
        _legenda(ax, handles)
        estilo_tcc.salvar(fig, AQUI / "figuras" / nome)
        plt.close(fig)


def configuracoes_sjm(ctx: dict) -> pd.DataFrame:
    estilo_tcc.aplicar_estilo()
    ibov = _nivel(ctx["retornos"]["ibov_mes"])
    fig, eixos = plt.subplots(len(CONFIGS_SJM), 1, figsize=(estilo_tcc.LARGURA_TEXTO, 1.15 * len(CONFIGS_SJM)), sharex=True)
    linhas = []
    for ax, (lam, k2) in zip(eixos, CONFIGS_SJM):
        modelo = sjm.ajustar_modelo_final(ctx["treino_proc"], ctx["retorno_treino"], 2, lam, k2)
        rotulos = modelo.predict_online(ctx["completo_proc"]).loc[:FIM_AVALIACAO]
        if (lam, k2) == OFICIAL:
            assert rotulos.equals(ctx["oficial_online"].reindex(rotulos.index)), "SJM refeito difere do artefato oficial"
        _pintar(ax, rotulos)
        ax.plot(ibov.index, ibov.values, color=estilo_tcc.SERIES[0])
        ax.set_xlim(ibov.index[0], ibov.index[-1])
        oficial = " (oficial)" if (lam, k2) == OFICIAL else ""
        ax.text(0.01, 0.92, rf"$\lambda = {lam:g}$, $\kappa^2 = {k2:g}${oficial}", transform=ax.transAxes, va="top", fontsize=7,
                bbox=dict(facecolor="white", edgecolor="none", pad=1))
        ax.tick_params(labelsize=7)
        treino, avaliacao = rotulos.loc[:FIM_TREINO], rotulos.loc[INICIO_AVALIACAO:]
        linhas.append([f"λ = {lam:g}, κ² = {k2:g}{oficial}", str(int(treino.sum())), str(len(treino)),
                       str(int((treino.diff().abs() > 0).sum())), str(int(avaliacao.sum())), str(len(avaliacao))])
    eixos[len(eixos) // 2].set_ylabel("Ibovespa (base 100)")
    _legenda(eixos[-1], [])
    estilo_tcc.salvar(fig, AQUI / "figuras" / "regime_configuracoes_sjm")
    plt.close(fig)
    tabelas.escrever("configuracoes_sjm", ["Configuração", "Meses em estresse no treino", "de", "Trocas no treino",
                                           "Meses em estresse na avaliação", "de"], linhas, AQUI / "tabelas")
    return pd.DataFrame(linhas)


def rodar() -> None:
    ctx = _contexto()
    print(grade(ctx).to_string(index=False))
    print(por_estado(ctx).round(4).to_string(index=False))
    print(correlacao_vix(ctx).to_string(index=False))
    figura_regime(ctx)
    print(configuracoes_sjm(ctx).to_string(index=False))


if __name__ == "__main__":
    rodar()
