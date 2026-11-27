"""Colunas de episódio da grade do regime: para cada λ (com κ² = 4), a fração de meses em
estresse nos episódios de referência, no rótulo do ajuste, e o número de meses em estresse na
avaliação, no rótulo online (2026-11-27).

Episódios (os do texto): 2º semestre de 2011, Covid-19 (fev/2020 a fev/2021) e o período de
2012 a 2019, tratado como calmo. O modelo é reajustado só no treino, com a mesma função do
oficial (`sjm.ajustar_modelo_final`); o de λ = 5 é conferido contra o regime oficial salvo.
Não altera o regime oficial nem os artefatos.

Saída: tabelas/grade_episodios.{md,tex}. Uso (da raiz): uv run python -m analises.regime_descricao.episodios"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from adda import configuracao
from mega_brain import painel
from regime import dados, executar, sjm
from relatorio import tabelas, tempos

AQUI = Path(__file__).resolve().parent
EPISODIOS = {"2011 (jul–dez)": ("2011-07", "2011-12"), "Covid (fev/2020–fev/2021)": ("2020-02", "2021-02"),
             "2012 a 2019": ("2012-01", "2019-12")}
GRADE_LAMBDA = (0, 1, 2, 5, 10, 20, 50)


def rodar() -> pd.DataFrame:
    cfg = configuracao.carregar()
    configuracao.aplicar(cfg)
    serie = dados.extrair_serie_mercado(painel.construir_painel())
    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"]
    oficial = json.loads((executar.RESULTADOS / "regime_final.json").read_text(encoding="utf-8"))
    linhas, registros = [], []
    for lam in GRADE_LAMBDA:
        modelo = sjm.ajustar_modelo_final(treino_proc, retorno_treino, executar.N_COMPONENTS, lam, executar.MAX_FEATS)
        ajuste = pd.Series(np.asarray(modelo.labels_), index=treino_proc.index)
        online = modelo.predict_online(completo_proc).loc[sjm.INICIO_AVALIACAO: sjm.FIM_AVALIACAO]
        if lam == executar.JUMP_PENALTY:
            assert ajuste.astype(int).tolist() == list(oficial["regime_treino"].values()), "ajuste de λ oficial difere do salvo"
            assert online.astype(int).tolist() == list(oficial["regime_avaliacao_online"].values()), "online de λ oficial difere do salvo"
        fracoes = {nome: ajuste.loc[inicio:fim] for nome, (inicio, fim) in EPISODIOS.items()}
        registros.append({"lambda": lam, **{nome: f"{int(s.sum())}/{len(s)}" for nome, s in fracoes.items()},
                          "estresse_na_avaliacao": int(online.sum()), "meses_da_avaliacao": len(online)})
        linhas.append([f"{lam:g}" + (" (oficial)" if lam == executar.JUMP_PENALTY else "")]
                      + [f"{int(s.sum())} de {len(s)} ({tabelas.num(100 * s.mean(), 0, sinal=False)}%)" for s in fracoes.values()]
                      + [f"{int(online.sum())} de {len(online)}"])
    tabelas.escrever("grade_episodios", ["λ (κ² = 4)", *EPISODIOS, "Estresse na avaliação (online)"], linhas, AQUI / "tabelas")
    return pd.DataFrame(registros)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        rodar()
    print((AQUI / "tabelas" / "grade_episodios.md").read_text())
