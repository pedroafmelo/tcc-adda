"""Dois testes de causa raiz, só com dados até 2021 (não muda a esteira nem a configuração).

T1  A instabilidade vem da escala do alvo? Mesma GRU da Combined (h=8, lr 1e-3, lote 256),
    mudando UMA coisa: no treino, o alvo vira z-score dentro de cada mês (média 0, desvio 1
    entre os membros). Se a rede passa a aprender ranking em vez de gastar as épocas
    corrigindo o nível, a correlação entre sementes sobe e a da rede sem treino cai.
T2  O sinal das features se inverte no tempo? IC médio de cada feature da Combined por
    período. A coluna 2019–2021 deve bater com o IC da descoberta gravado no manifest
    (checagem de alinhamento); 2022–2026 é só descritivo.
Uso (da raiz): uv run python -m analises.estabilidade_modelos.causa_raiz"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from mega_brain import consolidacao, contract, painel, runner, scoring, validation
from modelagem import dados, particao, recorrentes, sequencias, tuning
from relatorio import tempos
from analises.estabilidade_modelos.rodar import (
    AQUI, CONFIG_V5, LOOKBACK, SEMENTES, corr_entre_sementes, corr_mensal, metricas,
)

PERIODOS = {"2010–2015": ("2010", "2015"), "2016–2018": ("2016", "2018"), "2019–2021": ("2019", "2021"), "2022–2026": ("2022", "2026-05")}


def z_mensal(y: np.ndarray, datas: pd.Index) -> np.ndarray:
    z = pd.Series(y, index=datas).groupby(level=0).transform(lambda s: (s - s.mean()) / s.std())
    return z.fillna(0.0).to_numpy()


def walk_forward(seqs, ys, indice, janelas, alvo_treino, semente, params) -> tuple[pd.Series, float]:
    """Previsões fora da amostra + R² no treino (na escala do alvo usado no treino)."""
    datas = indice.get_level_values("data")
    teste, sq_res, sq_tot = [], 0.0, 0.0
    for j in janelas:
        tr, te = particao.mascaras_treino_teste(datas, j)
        y_tr = z_mensal(ys[tr], datas[tr]) if alvo_treino == "z_mes" else ys[tr]
        m = recorrentes.treinar_recorrente("gru", seqs[tr], y_tr, seed=semente, **params)
        sq_res += ((y_tr - recorrentes.prever_recorrente(m, seqs[tr])) ** 2).sum()
        sq_tot += ((y_tr - y_tr.mean()) ** 2).sum()
        teste.append(pd.Series(recorrentes.prever_recorrente(m, seqs[te]), index=indice[te]))
    return pd.concat(teste).sort_index(), 1 - sq_res / sq_tot


def t1(Xc, alvo, janelas, params) -> pd.DataFrame:
    seqs, ys, indice = sequencias.construir_sequencias(Xc, alvo, LOOKBACK)
    cru = {s: walk_forward(seqs, ys, indice, janelas, "bruto", s, {**params, "epocas": 0})[0] for s in SEMENTES}
    linhas = []
    for alvo_treino in ("bruto", "z_mes"):
        for epocas in (10, 50):
            prevs, r2s, ics, notas = {}, [], [], []
            for s in SEMENTES:
                prevs[s], r2 = walk_forward(seqs, ys, indice, janelas, alvo_treino, s, {**params, "epocas": epocas})
                met = metricas(prevs[s], alvo)[0]
                r2s.append(r2), ics.append(met["ic"]), notas.append(met["nota"])
            ens = metricas(pd.concat([prevs[s] for s in range(10)], axis=1).mean(axis=1), alvo)[0]
            linhas.append({
                "alvo_treino": alvo_treino, "epocas": epocas, "r2_treino": np.mean(r2s),
                "ic_media": np.mean(ics), "ic_dp": np.std(ics, ddof=1), "positivas": int(np.sum(np.array(ics) > 0)),
                "nota_media": np.mean(notas), "nota_dp": np.std(notas, ddof=1),
                "corr_sementes": corr_entre_sementes(prevs),
                "corr_crua": np.mean([corr_mensal(prevs[s], cru[s]) for s in SEMENTES]),
                "ic_ensemble": ens["ic"], "t_ensemble": ens["t"],
            })
            print(linhas[-1], flush=True)
    return pd.DataFrame(linhas)


def t2(configs, panel, alvo, config: str = "combined") -> pd.DataFrame:
    elegivel = contract.elegibilidade(panel)
    linhas = []
    for registro in configs[config]:
        # mesma conta da descoberta: feature crua normalizada, só membros, sem ffill (IC e Sharpe)
        bruto = validation.executar_candidata(registro["code"], panel)
        f = contract.normalizar_cross_sectional(bruto, elegivel).where(elegivel)
        ic = scoring.calcular_ic_mensal(f.dropna(), alvo)
        linha = {"id": registro["id"], "rota": registro["rota"], "ic_manifest": registro["ic_medio"]}
        linha |= {nome: ic[ini:fim].mean() for nome, (ini, fim) in PERIODOS.items()}
        # Sharpe da carteira dólar-neutra das candidatas (scoring.calcular_sharpe_carteira), por período
        datas = f.index.get_level_values("data")
        linha |= {f"sharpe {nome}": scoring.calcular_sharpe_carteira(
                      f[(datas >= pd.Timestamp(ini)) & (datas <= pd.Period(fim).end_time)], alvo)
                  for nome, (ini, fim) in PERIODOS.items()}
        linha["sharpe_manifest"] = registro["sharpe"]
        linhas.append(linha)
    return pd.DataFrame(linhas)


def escrever(r1: pd.DataFrame, r2: pd.DataFrame) -> None:
    v = lambda x, fmt="+.4f": "—" if pd.isna(x) else format(x, fmt).replace(".", ",")  # noqa: E731
    sinal = lambda a, b: "inverte" if np.sign(a) != np.sign(b) else "mantém"  # noqa: E731
    md = [
        "# Causa raiz — só dados até 2021 (não muda a esteira)", "",
        "Gerado por `causa_raiz.py`. Validação = walk-forward 2016–2021, GRU da Combined (h=8, lr 1e-3, lote 256),",
        "11 sementes (42 e 0–9). Única mudança testada: o alvo de treino (bruto x z-score dentro do mês).", "",
        "## T1 — escala do alvo", "",
        "| Alvo no treino | Épocas | R² treino (média) | IC médio ± desvio | IC > 0 | nota média ± desvio | corr sementes | corr c/ sem treino | IC ensemble (t) |",
        "|---|---|---|---|---|---|---|---|---|",
        *[f"| {r.alvo_treino} | {r.epocas} | {v(100 * r.r2_treino, '+.2f')}% | {v(r.ic_media)} ± {v(r.ic_dp, '.4f')} | {r.positivas}/11 | "
          f"{v(r.nota_media, '+.3f')} ± {v(r.nota_dp, '.3f')} | {v(r.corr_sementes, '.2f')} | {v(r.corr_crua, '.2f')} | {v(r.ic_ensemble)} ({v(r.t_ensemble, '+.2f')}) |"
          for r in r1.itertuples()], "",
        "## T2 — IC de cada feature da Combined por período", "",
        "`IC manifest` = IC da descoberta gravado na geração (deve bater com 2019–2021). 2022–2026 é só descritivo.", "",
        "| id | rota | IC manifest | " + " | ".join(PERIODOS) + " | 2010–2018 → 2019–2021 |", "|---|---|---|" + "---|" * (len(PERIODOS) + 1),
        *[f"| {r['id']} | {r['rota']} | {v(r['ic_manifest'])} | " + " | ".join(v(r[p]) for p in PERIODOS)
          + f" | {sinal((r['2010–2015'] + r['2016–2018']) / 2, r['2019–2021'])} |" for _, r in r2.iterrows()], "",
    ]
    (AQUI / "causa_raiz.md").write_text("\n".join(md), encoding="utf-8")


def rodar() -> None:
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    configs = consolidacao.montar_configuracoes(CONFIG_V5)
    comb = json.loads(CONFIG_V5.read_text(encoding="utf-8"))["modelos"]["combined"]
    params = {k: v for k, v in comb["params"].items() if k != "epocas"}
    janelas = particao.gerar_janelas_walk_forward(panel.index.get_level_values("data"), *tuning.JANELA_TUNING, treino_minimo_anos=2)
    r2 = t2(configs, panel, alvo)
    r2.to_csv(AQUI / "causa_raiz_features.csv", index=False)
    print(r2.round(4).to_string(), flush=True)
    r1 = t1(dados.montar_matriz_features(configs["combined"], panel), alvo, janelas, params)
    r1.to_csv(AQUI / "causa_raiz_alvo.csv", index=False)
    escrever(r1, r2)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # diagnóstico não entra no registro de tempos
        rodar()
    print((AQUI / "causa_raiz.md").read_text())
