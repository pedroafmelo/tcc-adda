"""Comparação de modelos com estatística t do IC (Orleans #178 e #188).

1. Validação 2016–2021 (onde a seleção foi feita): os 4 modelos de cada
   configuração, com os hiperparâmetros tunados, avaliados (a) na amostra de cada
   um e (b) na amostra COMUM aos quatro (mesmos ativos-mês) -- as redes
   recorrentes precisam de 12 meses de histórico e podem cobrir menos linhas.
2. Avaliação jan/2022–mai/2026: os 4 modelos escolhidos (janela toda e holdout).

t de Newey-West (modelagem.avaliacao.estatistica_t_ic). Saídas: validacao.md/.csv
e avaliacao.md/.csv. Uso (da raiz):
uv run python -m analises.comparacao_modelos.rodar"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from alocacao import previsoes_finais
from mega_brain import consolidacao, painel, runner
from modelagem import avaliacao, dados, orquestracao, particao, tuning

AQUI = Path(__file__).resolve().parent
INICIO_HOLDOUT = "2025-01-01"




def _linha_ic(previsoes: pd.Series, alvo: pd.Series) -> dict:
    r = avaliacao.avaliar_previsoes(previsoes, alvo)
    t, p, n = avaliacao.estatistica_t_ic(r.ic_mensal)
    return {"ic_medio": float(r.ic_medio), "t": t, "p": p, "n_meses": n, "sharpe_ls": float(r.sharpe)}


def _md(tabela: pd.DataFrame, titulo: str, nota: str) -> str:
    def fmt(coluna, v):
        if isinstance(v, float) and pd.isna(v):
            return ""
        if isinstance(v, float):
            sinal = "" if coluna.startswith("p") else "+"  # p-valor não tem sinal
            return f"{v:{sinal}.4f}".replace(".", ",")
        return str(v)
    cab = "| " + " | ".join(tabela.columns) + " |"
    sep = "|" + "---|" * len(tabela.columns)
    corpo = ["| " + " | ".join(fmt(c, v) for c, v in zip(tabela.columns, linha)) + " |" for linha in tabela.itertuples(index=False)]
    return "\n".join([f"# {titulo}", "", nota, "", cab, sep, *corpo, ""])


def validacao(panel: pd.DataFrame, alvo: pd.Series, modelos: dict, configs: dict, protocolo: dict | None) -> pd.DataFrame:
    linhas = []
    for nome, registros in configs.items():
        X = dados.montar_matriz_features(registros, panel)
        janelas = particao.gerar_janelas_walk_forward(X.index.get_level_values("data"), *tuning.JANELA_TUNING, treino_minimo_anos=2)
        previsoes = {m: orquestracao.prever_walk_forward(m, p, X, alvo, janelas, protocolo) for m, p in modelos[nome]["params_todos"].items()}
        comum = None
        for prev in previsoes.values():
            linhas_validas = prev.index[alvo.reindex(prev.index).notna().to_numpy()]
            comum = linhas_validas if comum is None else comum.intersection(linhas_validas)
        for m, prev in previsoes.items():
            propria, na_comum = _linha_ic(prev, alvo), _linha_ic(prev.loc[comum], alvo)
            linhas.append({
                "config": nome, "modelo": m, "escolhido": "sim" if m == modelos[nome]["modelo"] else "",
                "IC (própria)": propria["ic_medio"], "t (própria)": propria["t"], "meses (própria)": propria["n_meses"],
                "linhas (própria)": int(alvo.reindex(prev.index).notna().sum()),
                "IC (comum)": na_comum["ic_medio"], "t (comum)": na_comum["t"], "p (comum)": na_comum["p"],
                "meses (comum)": na_comum["n_meses"], "linhas (comum)": len(comum),
            })
            print(linhas[-1], flush=True)
    return pd.DataFrame(linhas)


def avaliacao_final(panel: pd.DataFrame, alvo: pd.Series, modelos: dict) -> pd.DataFrame:
    linhas = []
    for nome, prev in previsoes_finais.gerar_previsoes(panel).items():
        toda = _linha_ic(prev, alvo)
        holdout = _linha_ic(prev[prev.index.get_level_values("data") >= INICIO_HOLDOUT], alvo)
        linhas.append({
            "config": nome, "modelo": modelos[nome]["modelo"],
            "IC (2022–mai/26)": toda["ic_medio"], "t": toda["t"], "p": toda["p"], "meses": toda["n_meses"],
            "IC (holdout 2025–26)": holdout["ic_medio"], "t (holdout)": holdout["t"], "p (holdout)": holdout["p"], "meses (holdout)": holdout["n_meses"],
        })
    return pd.DataFrame(linhas)


def rodar() -> None:
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    configuracao = json.loads(consolidacao.CONFIGURACAO_FINAL.read_text(encoding="utf-8"))
    modelos, protocolo = configuracao["modelos"], configuracao.get("protocolo")  # v6: ensemble de 10, alvo z
    configs = consolidacao.montar_configuracoes()

    val = validacao(panel, alvo, modelos, configs, protocolo)
    val.to_csv(AQUI / "validacao.csv", index=False)
    (AQUI / "validacao.md").write_text(_md(val, "Comparação de modelos na validação (2016–2021)",
        "Hiperparâmetros tunados de cada modelo. t de Newey-West do IC médio contra zero. Amostra comum = mesmos ativos-mês nos 4 modelos."), encoding="utf-8")

    final = avaliacao_final(panel, alvo, modelos)
    final.to_csv(AQUI / "avaliacao.csv", index=False)
    (AQUI / "avaliacao.md").write_text(_md(final, "IC dos modelos escolhidos na avaliação",
        f"Configuração congelada ({'v6' if protocolo else 'v5'}; versões anteriores em subpastas). t de Newey-West do IC médio contra zero."), encoding="utf-8")


if __name__ == "__main__":
    rodar()
