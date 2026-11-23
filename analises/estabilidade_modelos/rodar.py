"""Estabilidade dos modelos (diagnóstico; NÃO muda a configuração congelada).

Pergunta: o IC da Combined variar ±0,02 só pela semente do treino é bug (a rede
não treina, ou treina errado) ou é a natureza de um sinal fraco com 53 meses?
Cada hipótese tem um número que a decide (ver resultado.md):

  H1  a rede sai da inicialização? (treinada x sem treino, curva por época)
  H2  a rede ganha de alternativas triviais? (média, OLS, composto de peso igual)
  H3  a variância por semente é típica? (RF/XGB por semente, erro-padrão do IC)
  H4  o IC é estável no tempo? (IC por ano, 2016–2026)

Validação = walk-forward 2016–2021 (a janela da seleção); avaliação = 2022-01..2026-05.
Uso (da raiz): uv run python -m analises.estabilidade_modelos.rodar"""

from __future__ import annotations

import itertools
import json
import tempfile
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from mega_brain import consolidacao, painel, runner
from modelagem import arvores, avaliacao, dados, orquestracao, particao, recorrentes, sequencias, tuning
from relatorio import tempos

AQUI = Path(__file__).resolve().parent
SEMENTES = [42, *range(10)]  # 42 = a oficial
CONFIG_V5 = AQUI.parent.parent / "modelagem" / "resultados" / "configuracao_final_v5.json"  # diagnóstico da v5
ENSEMBLE = list(range(10))  # média das previsões das sementes 0–9
EPOCAS_CURVA = [0, 1, 2, 5, 10, 20, 50]
LOOKBACK = 12


def metricas(prev: pd.Series, alvo: pd.Series) -> tuple[dict, pd.Series]:
    r = avaliacao.avaliar_previsoes(prev, alvo)
    t = avaliacao.estatistica_t_ic(r.ic_mensal)[0] if r.ic_mensal.notna().any() else np.nan
    y = alvo.reindex(prev.index)
    ok = y.notna()
    # R² fora da amostra contra prever zero (Gu, Kelly & Xiu 2020)
    r2 = 1 - ((y[ok] - prev[ok]) ** 2).sum() / (y[ok] ** 2).sum()
    return {"ic": r.ic_medio, "t": t, "sharpe_ls": r.sharpe, "nota": r.ic_medio + r.sharpe, "r2_oos": r2, "n": int(ok.sum())}, r.ic_mensal


def rede(X, alvo, modelo, params, janelas, semente, **troca):
    prever = recorrentes.prever_lstm if modelo == "lstm" else recorrentes.prever_gru
    fn = partial(prever, seed=semente, **{**params, **troca})
    return orquestracao.rodar_walk_forward_sequencial(fn, X, alvo, janelas, LOOKBACK)


def prever_media(X_tr, y_tr, X_te):
    return pd.Series(y_tr.mean(), index=X_te.index)


def prever_ols(X_tr, y_tr, X_te):
    return pd.Series(LinearRegression().fit(X_tr, y_tr).predict(X_te), index=X_te.index)


def prever_composto(X_tr, y_tr, X_te):
    """Peso igual nas features (já em z-score); só o sinal de cada uma vem do treino."""
    return X_te @ np.sign(X_tr.corrwith(y_tr, method="spearman"))


def corr_mensal(a: pd.Series, b: pd.Series) -> float:
    """Correlação de Spearman média, mês a mês, entre dois conjuntos de previsões."""
    df = pd.concat([a, b], axis=1, join="inner").dropna()
    return df.groupby(level="data").apply(lambda g: g.iloc[:, 0].corr(g.iloc[:, 1], method="spearman")).mean()


def corr_entre_sementes(prevs: dict[int, pd.Series]) -> float:
    return float(np.mean([corr_mensal(prevs[a], prevs[b]) for a, b in itertools.combinations(prevs, 2)]))


def curva(X, alvo, modelo, params, janelas, semente=42) -> pd.DataFrame:
    """Treina com 0, 1, 2, ... épocas (mesma semente: k épocas = as k primeiras de
    um treino mais longo) e mede o ajuste no treino e o IC fora da amostra."""
    seqs, ys, indice = sequencias.construir_sequencias(X, alvo, LOOKBACK)
    datas = indice.get_level_values("data")
    linhas = []
    for k in EPOCAS_CURVA:
        teste, sq_res, sq_y = [], 0.0, 0.0
        for j in janelas:
            tr, te = particao.mascaras_treino_teste(datas, j)
            m = recorrentes.treinar_recorrente(modelo, seqs[tr], ys[tr], seed=semente, **{**params, "epocas": k})
            sq_res += ((ys[tr] - recorrentes.prever_recorrente(m, seqs[tr])) ** 2).sum()
            sq_y += (ys[tr] ** 2).sum()
            teste.append(pd.Series(recorrentes.prever_recorrente(m, seqs[te]), index=indice[te]))
        met, _ = metricas(pd.concat(teste).sort_index(), alvo)
        linhas.append({"epocas": k, "r2_treino": 1 - sq_res / sq_y, **met})
        print("curva", k, round(met["ic"], 4), flush=True)
    return pd.DataFrame(linhas)


def rodar() -> None:
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    configs = consolidacao.montar_configuracoes(CONFIG_V5)
    escolha = json.loads(CONFIG_V5.read_text(encoding="utf-8"))["modelos"]
    datas = panel.index.get_level_values("data")
    janelas = {
        "validacao": particao.gerar_janelas_walk_forward(datas, *tuning.JANELA_TUNING, treino_minimo_anos=2),
        "avaliacao": particao.gerar_janelas_walk_forward(datas, *painel.JANELA_AVALIACAO),
    }
    X = {nome: dados.montar_matriz_features(configs[nome], panel) for nome in configs}
    comb = escolha["combined"]
    Xc = X["combined"]

    rodadas, ic_mensais = [], {}

    def registrar(janela, modelo, semente, prev):
        met, ic = metricas(prev, alvo)
        rodadas.append({"janela": janela, "modelo": modelo, "semente": semente, **met})
        ic_mensais[(janela, modelo, semente)] = ic
        print(janela, modelo, semente, round(met["ic"], 4), flush=True)

    # H1a — cada rede escolhida (semente 42) contra a mesma rede sem treino
    h1 = []
    for nome, m in escolha.items():
        treinada = rede(X[nome], alvo, m["modelo"], m["params"], janelas["avaliacao"], 42)
        crua = rede(X[nome], alvo, m["modelo"], m["params"], janelas["avaliacao"], 42, epocas=0)
        h1.append({"config": nome, "modelo": f"{m['modelo']} h={m['params']['hidden_size']}, {m['params']['epocas']} ép.",
                   "corr": corr_mensal(treinada, crua), "ic_treinada": metricas(treinada, alvo)[0]["ic"],
                   "ic_crua": metricas(crua, alvo)[0]["ic"]})
    h1 = pd.DataFrame(h1)

    # H1b — curva por época da GRU da Combined, só na validação (decisões de épocas saem daqui)
    h1b = curva(Xc, alvo, comb["modelo"], comb["params"], janelas["validacao"])

    # H1c/H3 — sementes: GRU escolhida (+ sem treino), LSTM da grade (só validação), RF e XGB
    prevs = {}
    for janela, js in janelas.items():
        for s in SEMENTES:
            prevs[(janela, "gru", s)] = p = rede(Xc, alvo, "gru", comb["params"], js, s)
            registrar(janela, "gru", s, p)
            if janela == "avaliacao":
                prevs[(janela, "gru_crua", s)] = rede(Xc, alvo, "gru", comb["params"], js, s, epocas=0)
            if janela == "validacao":
                p = rede(Xc, alvo, "lstm", comb["params_todos"]["lstm"], js, s)
                prevs[(janela, "lstm", s)] = p
                registrar(janela, "lstm", s, p)
            for modelo, fn in (("random_forest", arvores.prever_random_forest), ("xgboost", arvores.prever_xgboost)):
                p = orquestracao.rodar_walk_forward(partial(fn, seed=s, **comb["params_todos"][modelo]), Xc, alvo, js)
                prevs[(janela, modelo, s)] = p
                registrar(janela, modelo, s, p)
        # H2 — alternativas triviais (sem semente)
        for modelo, fn in (("media_treino", prever_media), ("ols", prever_ols), ("composto", prever_composto)):
            registrar(janela, modelo, None, orquestracao.rodar_walk_forward(fn, Xc, alvo, js))
        for modelo in ("gru", "random_forest", "xgboost"):
            registrar(janela, f"{modelo}_ensemble", None, pd.concat([prevs[(janela, modelo, s)] for s in ENSEMBLE], axis=1).mean(axis=1))

    tabela = pd.DataFrame(rodadas)
    tabela.to_csv(AQUI / "rodadas.csv", index=False)
    h1b.to_csv(AQUI / "curva_epocas.csv", index=False)

    # resumo por semente
    sem = []
    for (janela, modelo), g in tabela[tabela.semente.notna()].groupby(["janela", "modelo"], sort=False):
        por = {s: prevs[(janela, modelo, s)] for s in SEMENTES}
        sem.append({
            "janela": janela, "modelo": modelo,
            "ic_42": g.set_index("semente").ic[42], "ic_media": g.ic.mean(), "ic_dp": g.ic.std(ddof=1),
            "ic_min": g.ic.min(), "ic_max": g.ic.max(), "positivas": int((g.ic > 0).sum()),
            "ep_ic": (g.ic / g.t).abs().mean(),  # erro-padrão Newey-West do IC médio de UMA rodada
            "nota_media": g.nota.mean(), "nota_dp": g.nota.std(ddof=1),
            "corr_sementes": corr_entre_sementes(por),
            "corr_crua": np.mean([corr_mensal(por[s], prevs[(janela, "gru_crua", s)]) for s in SEMENTES])
            if modelo == "gru" and (janela, "gru_crua", 42) in prevs else np.nan,
        })
    sem = pd.DataFrame(sem)

    # H4 — IC por ano (validação e avaliação juntas: 2016–2026)
    por_ano = {}
    for modelo, s in (("gru", 42), ("gru_ensemble", None), ("ols", None), ("composto", None), ("random_forest", 42), ("xgboost", 42)):
        ic = pd.concat([ic_mensais[(j, modelo, s)] for j in janelas])
        por_ano[f"{modelo}" + (f" (semente {s})" if s is not None else "")] = ic.groupby(ic.index.year).mean()
    gru_anos = pd.DataFrame({s: pd.concat([ic_mensais[(j, "gru", s)] for j in janelas]) for s in SEMENTES})
    gru_anos = gru_anos.groupby(gru_anos.index.year).mean()
    por_ano["gru: média das sementes"] = gru_anos.mean(axis=1)
    por_ano["gru: desvio entre sementes"] = gru_anos.std(axis=1, ddof=1)
    por_ano = pd.DataFrame(por_ano).T

    escrever(h1, h1b, sem, tabela, por_ano)


def escrever(h1, h1b, sem, tabela, por_ano) -> None:
    v = lambda x, fmt="+.4f": "—" if pd.isna(x) else format(x, fmt).replace(".", ",")  # noqa: E731
    md = [
        "# Estabilidade dos modelos — diagnóstico (não muda a configuração congelada)", "",
        "Gerado por `rodar.py`. Combined v5, features e hiperparâmetros congelados; validação = walk-forward",
        "2016–2021 (janela da seleção), avaliação = 2022-01..2026-05. Sementes: 42 (oficial) e 0–9.", "",
        "## H1a — a rede sai da inicialização? (avaliação, semente 42)", "",
        "Correlação de Spearman média, mês a mês, entre as previsões da rede treinada e as da MESMA rede",
        "sem treino (mesma semente). Bug da v1: 0,98.", "",
        "| Config | Modelo escolhido | corr(treinada, sem treino) | IC treinada | IC sem treino |", "|---|---|---|---|---|",
        *[f"| {r.config} | {r.modelo} | {v(r.corr, '.2f')} | {v(r.ic_treinada)} | {v(r.ic_crua)} |" for r in h1.itertuples()], "",
        "## H1b — curva por época (GRU da Combined, h=8, lr 1e-3, lote 256; validação 2016–2021, semente 42)", "",
        "| Épocas | R² no treino | IC validação | t (NW) | R² fora da amostra | nota (IC + Sharpe) |", "|---|---|---|---|---|---|",
        *[f"| {r.epocas} | {v(100 * r.r2_treino, '+.2f')}% | {v(r.ic)} | {v(r.t, '+.2f')} | {v(100 * r.r2_oos, '+.2f')}% | {v(r.nota, '+.3f')} |" for r in h1b.itertuples()], "",
        "## H1c/H3 — variação por semente (11 sementes)", "",
        "`ep. do IC` = erro-padrão Newey-West do IC médio de UMA rodada (só pelo número de meses).",
        "`corr sementes` = correlação média das previsões entre pares de sementes.", "",
        "| Janela | Modelo | IC sem. 42 | IC médio ± desvio | mín.–máx. | IC > 0 | ep. do IC | nota média ± desvio | corr sementes | corr c/ sem treino |",
        "|---|---|---|---|---|---|---|---|---|---|",
        *[f"| {r.janela} | {r.modelo} | {v(r.ic_42)} | {v(r.ic_media)} ± {v(r.ic_dp, '.4f')} | {v(r.ic_min)} a {v(r.ic_max)} | {r.positivas}/11 | "
          f"{v(r.ep_ic, '.4f')} | {v(r.nota_media, '+.3f')} ± {v(r.nota_dp, '.3f')} | {v(r.corr_sementes, '.2f')} | {v(r.corr_crua, '.2f')} |" for r in sem.itertuples()], "",
        "## H2 — alternativas triviais e ensemble de sementes (sem semente)", "",
        "Ensemble = média das previsões das sementes 0–9. Composto = soma das features em z-score com o sinal do treino.", "",
        "| Janela | Modelo | IC | t (NW) | Sharpe L/S | R² fora da amostra | linhas |", "|---|---|---|---|---|---|---|",
        *[f"| {r.janela} | {r.modelo} | {v(r.ic)} | {v(r.t, '+.2f')} | {v(r.sharpe_ls, '+.3f')} | {v(100 * r.r2_oos, '+.2f')}% | {r.n} |"
          for r in tabela[tabela.semente.isna()].itertuples()], "",
        "## H4 — IC médio por ano (2016–2021 validação, 2022–2026 avaliação)", "",
        "| Modelo | " + " | ".join(str(a) for a in por_ano.columns) + " |", "|---|" + "---|" * len(por_ano.columns),
        *[f"| {nome} | " + " | ".join(v(x, '+.3f') for x in linha) + " |" for nome, linha in por_ano.iterrows()], "",
    ]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # diagnóstico não entra no registro de tempos
        rodar()
    print((AQUI / "resultado.md").read_text())
