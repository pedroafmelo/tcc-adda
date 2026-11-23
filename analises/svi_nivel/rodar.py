"""Auditoria: alguma feature da configuração congelada depende do NÍVEL do SVI
(índice 0–100 do Google Trends)? (Orleans #78)

O Google normaliza cada termo pelo pico da janela da coleta: a série inteira do
termo é multiplicada por uma constante desconhecida, que depende do futuro
(look-ahead). Uma feature está livre disso se e somente se o seu valor
NORMALIZADO não muda quando o Trends de cada termo é multiplicado por uma
constante positiva arbitrária. Teste: 3 reescalas aleatórias por termo
(empresa/ticker por ativo, setor por termo setorial, macro por termo) e
correlação (Spearman) entre a feature original e a reescalada nos membros.
A mesma regra virou critério de elegibilidade (validation.checar_invariancia_escala,
2026-11-21); auditoria_v4.* guarda o resultado sobre a configuração v4, antes dela.
Gera resultado.md e resultado.csv. Uso (da raiz):
uv run python -m analises.svi_nivel.rodar"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from mega_brain import consolidacao, contract, painel, validation

AQUI = Path(__file__).resolve().parent
LIMIAR = validation.LIMIAR_INVARIANCIA


def rodar() -> pd.DataFrame:
    panel = painel.construir_painel()
    elegivel = contract.elegibilidade(panel)
    configs = consolidacao.montar_configuracoes()
    registros = {r["id"]: (rota, r) for rota in ("baseline", "structured", "dspy") for r in configs[rota]}
    reescalados = [validation.reescalar_trends(panel, s) for s in range(3)]

    linhas = []
    for fid, (rota, registro) in registros.items():
        original = contract.normalizar_cross_sectional(validation.executar_candidata(registro["code"], panel), elegivel)
        correlacoes = []
        for outro in reescalados:
            novo = contract.normalizar_cross_sectional(validation.executar_candidata(registro["code"], outro), elegivel)
            par = pd.concat([original, novo], axis=1)[elegivel].dropna()
            correlacoes.append(par.iloc[:, 0].corr(par.iloc[:, 1], method="spearman") if len(par) else np.nan)
        usa_trends = "trends_" in registro["code"]
        minimo = float(np.nanmin(correlacoes)) if not all(np.isnan(correlacoes)) else np.nan
        linhas.append({
            "id": fid, "rota": rota, "usa_trends": usa_trends, "correlacao_minima": minimo,
            "invariante_a_escala": (not usa_trends) or (minimo >= LIMIAR),
            "justificativa": registro["justificativa"][:110],
        })
    tabela = pd.DataFrame(linhas).sort_values(["invariante_a_escala", "rota", "id"])
    tabela.to_csv(AQUI / "resultado.csv", index=False)

    dependentes = tabela[~tabela["invariante_a_escala"]]
    md = [
        "# Auditoria: dependência do nível do SVI (Google Trends)", "",
        "Feature invariante = valor normalizado inalterado quando cada termo do Trends é multiplicado por uma",
        f"constante arbitrária (3 reescalas; correlação de Spearman mínima ≥ {LIMIAR}).", "",
        f"**{len(dependentes)} de {len(tabela)} features dependem do nível do SVI.**", "",
        "| id | rota | usa Trends | correlação mínima | invariante | justificativa |", "|---|---|---|---|---|---|",
        *[f"| {l.id} | {l.rota} | {'sim' if l.usa_trends else 'não'} | "
          f"{'—' if pd.isna(l.correlacao_minima) else f'{l.correlacao_minima:.4f}'.replace('.', ',')} | "
          f"{'sim' if l.invariante_a_escala else '**não**'} | {l.justificativa} |" for l in tabela.itertuples()], "",
    ]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return tabela


if __name__ == "__main__":
    t = rodar()
    print(t[["id", "rota", "usa_trends", "correlacao_minima", "invariante_a_escala"]].to_string(index=False))
