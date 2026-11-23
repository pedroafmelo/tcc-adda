"""Pré-teste da v6 (spec 2026-11-22, item 10) — só dados até 2021, informativo:
não muda a regra. GRU da Combined (h=8, lr 1e-3, lote 256) com o protocolo v6
(alvo z do mês + early stopping), 11 sementes, uma por vez: distribuição de E*,
correlação entre sementes, correlação com a rede sem treino e IC; e o ensemble
de 10 (sementes 0–9), que é o que a v6 usa.
Uso (da raiz): uv run python -m analises.estabilidade_modelos.pre_teste_v6"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from mega_brain import consolidacao, painel, runner
from modelagem import dados, orquestracao, particao, recorrentes, selecao, tuning
from relatorio import tempos
from analises.estabilidade_modelos.rodar import (
    AQUI, CONFIG_V5, SEMENTES, corr_entre_sementes, corr_mensal, metricas,
)

PARAMS = {"hidden_size": 8, "taxa_aprendizado": 1e-3, "tamanho_lote": 256}


def rodar() -> None:
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    X = dados.montar_matriz_features(consolidacao.montar_configuracoes(CONFIG_V5)["combined"], panel)
    janelas = particao.gerar_janelas_walk_forward(panel.index.get_level_values("data"), *tuning.JANELA_TUNING, treino_minimo_anos=2)

    prevs, cru, linhas = {}, {}, []
    for s in SEMENTES:
        recorrentes.EPOCAS_ESCOLHIDAS.clear()
        prevs[s] = orquestracao.prever_walk_forward("gru", PARAMS, X, alvo, janelas, selecao.PROTOCOLO_V6, sementes=[s])
        epocas = [e["epoca_otima"] for e in recorrentes.EPOCAS_ESCOLHIDAS]
        cru[s] = orquestracao.prever_walk_forward("gru", {**PARAMS, "epocas": 0, "seed": s}, X, alvo, janelas)
        met = metricas(prevs[s], alvo)[0]
        linhas.append({"semente": s, "epocas_por_fold": epocas, "ic": met["ic"], "nota": met["nota"], "corr_crua": corr_mensal(prevs[s], cru[s])})
        print(linhas[-1], flush=True)
    tabela = pd.DataFrame(linhas)
    ens = metricas(pd.concat([prevs[s] for s in range(10)], axis=1).mean(axis=1), alvo)[0]
    todas_epocas = np.concatenate(tabela.epocas_por_fold.to_numpy())

    v = lambda x, fmt="+.4f": format(x, fmt).replace(".", ",")  # noqa: E731
    v5 = pd.read_csv(AQUI / "causa_raiz_alvo.csv").query("alvo_treino == 'bruto' and epocas == 10").iloc[0]  # mesma janela e sementes
    md = [
        "# Pré-teste da v6 — só dados até 2021 (informativo; não muda a regra)", "",
        "Gerado por `pre_teste_v6.py`. GRU da Combined (h=8, lr 1e-3, lote 256), alvo z do mês + early stopping",
        "(até 100 épocas, paciência 5, validação interna = últimos 24 meses do treino, retreino com os mesmos passos).",
        "Walk-forward 2016–2021 (6 folds), 11 sementes (42 e 0–9).", "",
        "| Medida | v5 (10 épocas, alvo cru) | v6 (alvo z + early stopping) |", "|---|---|---|",
        f"| E* (épocas escolhidas, mediana; mín.–máx.) | 10 fixo | {int(np.median(todas_epocas))} ({todas_epocas.min()}–{todas_epocas.max()}) |",
        f"| IC médio ± desvio entre sementes | {v(v5.ic_media)} ± {v(v5.ic_dp, '.4f')} | {v(tabela.ic.mean())} ± {v(tabela.ic.std(ddof=1), '.4f')} |",
        f"| Sementes com IC > 0 | {v5.positivas}/11 | {(tabela.ic > 0).sum()}/11 |",
        f"| Nota média ± desvio | {v(v5.nota_media, '+.3f')} ± {v(v5.nota_dp, '.3f')} | {v(tabela.nota.mean(), '+.3f')} ± {v(tabela.nota.std(ddof=1), '.3f')} |",
        f"| Correlação entre sementes | {v(v5.corr_sementes, '.2f')} | {v(corr_entre_sementes(prevs), '.2f')} |",
        f"| Correlação com a rede sem treino | {v(v5.corr_crua, '.2f')} | {v(tabela.corr_crua.mean(), '.2f')} |",
        f"| Ensemble de 10 (sementes 0–9): IC (t) | {v(v5.ic_ensemble)} ({v(v5.t_ensemble, '+.2f')}) | {v(ens['ic'])} ({v(ens['t'], '+.2f')}) |",
        f"| Ensemble de 10: nota | — | {v(ens['nota'], '+.3f')} |", "",
        "Coluna v5: `causa_raiz_alvo.csv` (mesma janela, mesmas sementes).", "",
        "| Semente | E* por fold (2016…2021) | IC | nota | corr. c/ sem treino |", "|---|---|---|---|---|",
        *[f"| {r.semente} | {r.epocas_por_fold} | {v(r.ic)} | {v(r.nota, '+.3f')} | {v(r.corr_crua, '.2f')} |" for r in tabela.itertuples()], "",
    ]
    (AQUI / "pre_teste_v6.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # diagnóstico não entra no registro de tempos
        rodar()
    print((AQUI / "pre_teste_v6.md").read_text())
