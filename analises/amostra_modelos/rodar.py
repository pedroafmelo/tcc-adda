"""Tamanho da amostra dos modelos de previsão (2026-11-27).

Dá fonte a números do texto que não tinham arquivo:
1. Membros do índice por mês (mínimo, máximo e mediana), no painel todo e por janela.
2. Ativos-mês descartados por feature incompleta, por configuração: das linhas com alvo
   (membros do índice com retorno do mês seguinte), quantas ficam completas sem o
   preenchimento com o último valor, quantas ficam com ele e quantas são descartadas.
3. Redução da amostra das redes (12 meses completos) em relação às árvores, por bloco anual
   de treino e de teste, na validação e na avaliação.
4. Número efetivo de ativos por mês (linhas de teste ÷ meses), na validação e na avaliação.

Usa as funções da esteira (`modelagem.dados`, `modelagem.sequencias`, `modelagem.particao`);
nada é treinado. Saída: resultado.md, membros_por_mes.csv e blocos.csv.
Uso (da raiz): uv run python -m analises.amostra_modelos.rodar"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd

from adda import configuracao
from mega_brain import consolidacao, contract, painel, runner, validation
from modelagem import dados, orquestracao, particao, sequencias, tuning
from relatorio import tabelas, tempos

AQUI = Path(__file__).resolve().parent
n = lambda v, casas=0: tabelas.num(v, casas, sinal=False)  # noqa: E731


def _membros(panel: pd.DataFrame, cfg) -> tuple[pd.Series, list[str]]:
    membros = panel["peso_ibov"].notna().groupby(level="data").sum().loc[: cfg.treino["janela_avaliacao"][1]]
    membros.rename("membros").to_csv(AQUI / "membros_por_mes.csv")
    janelas = {"Painel (jan/2010 a mai/2026)": (None, None), "2010 a 2015": (None, "2015-12"),
               "Validação (2016 a 2021)": ("2016-01", "2021-12"), "Avaliação (jan/2022 a mai/2026)": ("2022-01", None)}
    md = ["| Janela | Meses | Mínimo | Máximo | Mediana | Média |", "|---|---|---|---|---|---|"]
    for nome, (inicio, fim) in janelas.items():
        s = membros.loc[inicio:fim]
        md.append(f"| {nome} | {len(s)} | {int(s.min())} ({s.idxmin():%m/%Y}) | {int(s.max())} ({s.idxmax():%m/%Y}) | "
                  f"{n(s.median(), 1)} | {n(s.mean(), 1)} |")
    md += ["", f"No painel todo, {int((membros < 70).sum())} dos {len(membros)} meses têm menos de 70 membros e "
           f"{int((membros > 90).sum())} têm mais de 90."]
    return membros, md


def rodar() -> None:
    cfg = configuracao.carregar()
    configuracao.aplicar(cfg)
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    elegivel = contract.elegibilidade(panel)
    _, md_membros = _membros(panel, cfg)
    janelas = {"validação": tuning.JANELA_TUNING, "avaliação": tuple(cfg.treino["janela_avaliacao"])}

    descarte = ["| Configuração | Linhas com alvo | Completas sem preencher | Completas com o preenchimento | Descartadas |", "|---|---|---|---|---|"]
    efetivo = ["| Configuração | Janela | Meses | Árvores: linhas de teste | Árvores: ativos por mês | Redes: linhas de teste | Redes: ativos por mês | Redução no teste |",
               "|---|---|---|---|---|---|---|---|"]
    blocos = []
    for nome, registros in consolidacao.montar_configuracoes().items():
        X = dados.montar_matriz_features(registros, panel)
        X_arvores, _ = dados.linhas_completas(X, alvo)
        sem_preencher = pd.DataFrame({r["id"]: contract.normalizar_cross_sectional(validation.executar_candidata(r["code"], panel), elegivel)
                                      for r in registros}, index=panel.index)
        com_alvo = int(alvo.notna().sum())
        descarte.append(f"| {nome} | {com_alvo} | {int((sem_preencher.notna().all(axis=1) & alvo.notna()).sum())} | {len(X_arvores)} | "
                        f"{com_alvo - len(X_arvores)} ({n(100 * (1 - len(X_arvores) / com_alvo), 1)}%) |")
        datas_arvores = X_arvores.index.get_level_values("data")
        datas_redes = sequencias.construir_sequencias(X, alvo, orquestracao.LOOKBACK)[2].get_level_values("data")
        for rotulo, janela in janelas.items():
            total = {"arvores": 0, "redes": 0}
            meses = 0
            for j in particao.gerar_janelas_walk_forward(X.index.get_level_values("data"), *janela):
                (treino_a, teste_a), (treino_r, teste_r) = particao.mascaras_treino_teste(datas_arvores, j), particao.mascaras_treino_teste(datas_redes, j)
                blocos.append({"configuracao": nome, "janela": rotulo, "ano_teste": j.ano, "treino_arvores": int(treino_a.sum()),
                               "treino_redes": int(treino_r.sum()), "reducao_treino_pct": 100 * (1 - treino_r.sum() / treino_a.sum()),
                               "teste_arvores": int(teste_a.sum()), "teste_redes": int(teste_r.sum()),
                               "reducao_teste_pct": 100 * (1 - teste_r.sum() / teste_a.sum())})
                total["arvores"] += int(teste_a.sum())
                total["redes"] += int(teste_r.sum())
                meses += len(pd.date_range(j.teste_inicio, j.teste_fim, freq="MS"))
            efetivo.append(f"| {nome} | {rotulo} | {meses} | {total['arvores']} | {n(total['arvores'] / meses, 1)} | {total['redes']} | "
                           f"{n(total['redes'] / meses, 1)} | {n(100 * (1 - total['redes'] / total['arvores']), 1)}% |")
    b = pd.DataFrame(blocos)
    b.to_csv(AQUI / "blocos.csv", index=False)
    faixas = ["| Configuração | Janela | Redução no treino, por bloco | Redução no teste, por bloco |", "|---|---|---|---|"]
    for (nome, rotulo), g in b.groupby(["configuracao", "janela"], sort=False):
        faixas.append(f"| {nome} | {rotulo} | de {n(g['reducao_treino_pct'].min(), 1)}% a {n(g['reducao_treino_pct'].max(), 1)}% | "
                      f"de {n(g['reducao_teste_pct'].min(), 1)}% a {n(g['reducao_teste_pct'].max(), 1)}% |")

    md = ["# Tamanho da amostra dos modelos de previsão (v6)", "",
          "Gerado por `analises/amostra_modelos/rodar.py`. Mês a mês em `membros_por_mes.csv`; bloco a bloco em `blocos.csv`.", "",
          "## Membros do índice por mês", "", *md_membros, "",
          "## Ativos-mês descartados por feature incompleta", "",
          "Linhas com alvo = membros do índice no mês com retorno do mês seguinte. O preenchimento repete o último valor do próprio ativo, sem limite de meses.", "",
          *descarte, "", "## Redução da amostra das redes em relação às árvores", "",
          f"As redes exigem {orquestracao.LOOKBACK} meses completos de todas as features. Faixa entre os blocos anuais de cada janela.", "",
          *faixas, "", "## Número efetivo de ativos por mês", "", *efetivo, ""]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        rodar()
    print((AQUI / "resultado.md").read_text())
