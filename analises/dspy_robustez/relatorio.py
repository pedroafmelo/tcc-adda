"""Resultado do teste de robustez da DSPy, lado a lado com a v7 (depois das fases de rodar.py).

Uso (da raiz): uv run python -m analises.dspy_robustez.relatorio"""

from __future__ import annotations

import json
import re
import tempfile
from collections import Counter
from functools import partial
from pathlib import Path

import pandas as pd

import run_backtest
from adda import configuracao as cfgmod
from alocacao import previsoes_finais
from analises.atribuicao import rodar as atribuicao
from analises.comparacao_modelos.rodar import _linha_ic
from analises.dspy_robustez import rodar as rob
from analises.estabilidade_modelos.causa_raiz import t2
from analises.features_escala.rodar import _similaridade
from analises.features_pool.rodar import TIPOS, colunas_usadas, tipo
from mega_brain import consolidacao, painel, runner, validation
from relatorio import tempos

AQUI = rob.AQUI
RAIZ = rob.RAIZ
VERSOES = {
    "v7 (oficial)": {"config": RAIZ / "artefatos" / "v6" / "configuracao.json",
                     "backtest": RAIZ / "alocacao" / "resultados" / "versoes" / "v7_rede_calibrada" / "comparacao_run_backtest.json"},
    "robustez": {"config": rob.CFG.pasta_artefatos / "configuracao.json",
                 "backtest": rob.CFG.pasta_saidas / "backtest" / "comparacao_run_backtest.json"},
}
v = lambda x, c=4: "—" if x is None or pd.isna(x) else f"{x:+.{c}f}".replace(".", ",").replace("-", "−")  # noqa: E731
pct = lambda x: f"{100 * x:+.1f}%".replace(".", ",").replace("-", "−")  # noqa: E731


def _similaridade_rodadas(registros: list[dict], panel: pd.DataFrame) -> float:
    """Como no texto (analises/features_escala): Top-10 de cada rodada sozinha, valores até 2021, só membros."""
    tops = {rd: consolidacao.selecionar_top_n([r for r in registros if r.get("rodada") == rd], "dspy", panel) for rd in (1, 2)}
    rec = {rd: [validation.recorte_redundancia(x, panel) for x in consolidacao._normalizadas(t, panel)] for rd, t in tops.items()}
    return _similaridade(rec[1], rec[2])


def _alfa_ativo_combined(panel: pd.DataFrame, versao: dict) -> dict:
    """Regressão da subseção 5.2.7 (Carhart, fatores próprios, NW) do retorno ativo líquido
    da Combined com regime, com as carteiras refeitas e conferidas contra o backtest da versão."""
    gerar = previsoes_finais.gerar_previsoes
    antigos = previsoes_finais.CONFIGURACAO_FINAL, run_backtest.RESULTADOS_JSON
    previsoes_finais.CONFIGURACAO_FINAL, run_backtest.RESULTADOS_JSON = versao["config"], versao["backtest"]
    previsoes_finais.gerar_previsoes = partial(gerar, caminho=versao["config"])
    try:
        series = atribuicao.carteiras(panel)
    finally:
        previsoes_finais.gerar_previsoes = gerar
        previsoes_finais.CONFIGURACAO_FINAL, run_backtest.RESULTADOS_JSON = antigos
    indice = series["referencia_com_regime"]["liquido"].index
    X = atribuicao.fatores_mensais().shift(-1).reindex(indice)[atribuicao.MODELOS["carhart"]]
    ativo = series["combined_com_regime"]["liquido"] - series["referencia_com_regime"]["liquido"]
    return atribuicao.regredir(ativo, X)


def rodar() -> str:
    cfgmod.aplicar(rob.CFG)
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    colunas = list(panel.columns)
    out: dict[str, dict] = {}
    for nome, versao in VERSOES.items():
        conf = json.loads(versao["config"].read_text(encoding="utf-8"))
        registros = consolidacao.carregar_manifest(RAIZ / conf["manifest"])
        configs = consolidacao.montar_configuracoes(versao["config"])
        pool = [r for r in registros if r["rota"] == "dspy"]
        composicao = {}
        for conjunto, cands in (("Aceitas", pool), ("Top-10", configs["dspy"])):
            composicao[conjunto] = Counter(tipo(colunas_usadas(c["code"], colunas)) for c in cands)
        feats = {c: t2(configs, panel, alvo, c) for c in ("dspy", "combined")}
        previsoes = previsoes_finais.gerar_previsoes(panel, caminho=versao["config"], apenas=["dspy", "combined"])
        bt = json.loads(versao["backtest"].read_text(encoding="utf-8"))["estrategias"]
        out[nome] = {
            "composicao": composicao, "rodadas": Counter(r["rodada"] for r in pool),
            "melhor": configs["dspy"][0], "feats": feats,
            "similaridade": _similaridade_rodadas(registros, panel),
            "modelos": conf["modelos"], "ic_aval": {c: _linha_ic(p, alvo) for c, p in previsoes.items()},
            "ic_holdout": {c: _linha_ic(p[p.index.get_level_values("data") >= "2025-01-01"], alvo) for c, p in previsoes.items()},
            "bt": bt, "alfa": _alfa_ativo_combined(panel, versao),
        }
    of, rb = out["v7 (oficial)"], out["robustez"]
    assert round(of["similaridade"], 2) == 0.15 and round(of["alfa"]["b_const"] * 100, 2) == -0.27  # reproduz o texto

    custos = [json.loads(l) for l in rob.CUSTOS.read_text(encoding="utf-8").splitlines() if l.strip()]
    log = (AQUI / "logs" / "pipeline.log").read_text(encoding="utf-8", errors="replace")
    tentativas = re.findall(r"\[dspy r2 tentativa (\d+)\] (aceita|rejeitada na validação: .*)", log)
    rejeicoes = Counter(re.sub(r"\(.*", "", m.split(": ", 1)[1]).strip()[:70] for _, m in tentativas if m.startswith("rejeitada"))
    mipro = re.findall(r"Scores so far: \[(.*?)\]", log)
    notas_mipro = mipro[-1] if mipro else "—"

    md = ["# Teste de robustez da DSPy: rodada 2 com o MIPROv2 completo", "",
          "Gerado por `rodar.py` (fases) e `relatorio.py`. **Não substitui a v7.** A única diferença em relação à rodada 2 oficial "
          "(21/11/2026) é a otimização MIPROv2 completa (na oficial, 7 das 10 avaliações falharam por falta de crédito na API).", "",
          "## Protocolo (igual ao oficial)", "",
          "- **Base de conhecimento:** a do commit `08067a2` (a mesma do commit das rodadas, `edf69b8`), copiada em "
          "`base_conhecimento_08067a2/`: nome ADFS no schema, **sem** a seção \"Invariância à escala do Google Trends\" e sem a "
          "orientação sobre os zeros (incluídas depois, no commit `91c5817`, de 23/11/2026).",
          "- **Validação na geração e na métrica do MIPRO:** a das rodadas oficiais (`edf69b8`): sem o teste de escala, redundância "
          "contra as aceitas na amostra toda. A regra de escala do Trends entra na seleção do Top-10, como na v5/v6/v7.",
          "- **MIPROv2:** `auto=\"light\"`, métrica IC médio + Sharpe na descoberta (2019–2021), `anthropic/claude-sonnet-5` "
          "(max_tokens 8192, sem cache), trainset com as justificativas da Structured da rodada 2 oficial.",
          "- **Geração:** meta de 30 aceitas, teto de 90 tentativas. Pool da DSPy = rodada 1 oficial + rodada 2 nova; Structured, "
          "Baseline, regime, janelas, dados e alocação iguais aos da v7.",
          "- **Conferência:** antes de rodar, as 30 candidatas da rodada 2 oficial foram repontuadas com o painel de hoje e a validação "
          "oficial: diferença máxima 0 contra o manifest. Na Baseline e na Structured as features e os modelos são os oficiais "
          "(conferido); só DSPy e Combined passaram por seleção de modelo, treino e backtest.",
          f"- **MIPRO completo:** {notas_mipro.count(',') + 1 if mipro else 0} avaliações com nota, nenhuma chamada com erro da API "
          f"(o script aborta e não salva o programa se houver). Notas (× 100): {notas_mipro}.", "",
          "## Custo e requisições da rodada nova", "",
          "| Fase | Requisições | Tokens de entrada | Tokens de saída | Custo (litellm) |", "|---|---|---|---|---|"]
    for fase in ("mipro", "geracao"):
        f = [c for c in custos if c["fase"] == fase]
        md.append(f"| {fase} | {len(f)} | {sum(c['input_tokens'] for c in f)} | {sum(c['output_tokens'] for c in f)} | "
                  f"US$ {sum(c['custo_usd'] or 0 for c in f):.2f} |".replace(".", ","))
    md += [f"| **total** | **{len(custos)}** | | | **US$ {sum(c['custo_usd'] or 0 for c in custos):.2f}** |".replace(".", ","), "",
           f"Geração: {len(tentativas)} tentativas, {sum(m == 'aceita' for _, m in tentativas)} aceitas; rejeições: "
           f"{dict(rejeicoes) or 'nenhuma'}.", "",
           "## Tabela 1: composição (rota DSPy)", "",
           "| Conjunto | Versão | " + " | ".join(TIPOS) + " | Total |", "|---|---|" + "---|" * (len(TIPOS) + 1)]
    for conjunto in ("Aceitas", "Top-10"):
        for nome, o in out.items():
            c = o["composicao"][conjunto]
            md.append(f"| {conjunto} | {nome} | " + " | ".join(str(c[t]) for t in TIPOS) + f" | {sum(c.values())} |")
    md += ["", f"Top-10 da DSPy por rodada de origem: v7 {dict(Counter(r['rodada'] for r in consolidacao.montar_configuracoes(VERSOES['v7 (oficial)']['config'])['dspy']))}; "
           f"robustez {dict(Counter(r['rodada'] for r in consolidacao.montar_configuracoes(VERSOES['robustez']['config'])['dspy']))}.", "",
           "## Melhor candidata da DSPy (1ª do Top-10)", ""]
    for nome, o in out.items():
        m = o["melhor"]
        md += [f"**{nome}** (id {m['id']}, rodada {m['rodada']}): IC {v(m['ic_medio'])}, Sharpe {v(m['sharpe'], 2)} na descoberta. "
               f"\"{m['justificativa']}\"", ""]
    md += ["## IC e Sharpe das features (média simples, como na Tabela 6)", "",
           "| Configuração | Versão | IC descoberta | IC avaliação | Sharpe descoberta | Sharpe avaliação |", "|---|---|---|---|---|---|"]
    for c in ("dspy", "combined"):
        for nome, o in out.items():
            f = o["feats"][c]
            md.append(f"| {c} | {nome} | {v(f['2019–2021'].mean(), 3)} | {v(f['2022–2026'].mean(), 3)} | "
                      f"{v(f['sharpe 2019–2021'].mean(), 2)} | {v(f['sharpe 2022–2026'].mean(), 2)} |")
    md += ["", f"Correlação média entre as rodadas da DSPy (maior |correlação| de cada feature do Top-10 da rodada 1 com as da "
               f"rodada 2, dados até 2021, membros): v7 {v(of['similaridade'], 2)}; robustez {v(rb['similaridade'], 2)}.", "",
           "## Modelos", "",
           "| Configuração | Versão | Modelo escolhido | IC validação | IC avaliação (t) | IC 2025–26 (t) |", "|---|---|---|---|---|---|"]
    for c in ("dspy", "combined"):
        for nome, o in out.items():
            m, ic = o["modelos"][c], o["ic_aval"][c]
            md.append(f"| {c} | {nome} | {m['modelo']} | {v(m['ic_validacao'])} | {v(ic['ic_medio'])} ({v(ic['t'], 2)}) | "
                      f"{v(o['ic_holdout'][c]['ic_medio'])} ({v(o['ic_holdout'][c]['t'], 2)}) |")
    md += ["", "## Carteiras (líquido de 20 bps por perna, jan/2022–mai/2026)", "",
           "| Carteira | Regime | Versão | Acumulado líquido | Sharpe líquido | Máx. drawdown (bruto) | Giro |", "|---|---|---|---|---|---|---|"]
    for c in ("dspy", "combined"):
        for regime in ("com", "sem"):
            for nome, o in out.items():
                e = o["bt"][f"{c}_{regime}_regime"]
                md.append(f"| {c} | {regime} | {nome} | {pct(e['acumulado_liquido'])} | {v(e['sharpe_liquido'], 2)} | "
                          f"{pct(e['max_drawdown'])} | {v(e['turnover_medio'], 2)} |")
    md += ["", "## Alfa ativo líquido da Combined (com regime; Carhart, fatores próprios, t de Newey-West)", "",
           "| Versão | α % a.m. (t) | R² |", "|---|---|---|",
           *[f"| {nome} | {v(o['alfa']['b_const'] * 100, 2)} ({v(o['alfa']['t_const'], 2)}) | {v(o['alfa']['r2'], 2)} |" for nome, o in out.items()], "",
           *([f"Na robustez, o IC de validação da DSPy ({v(rb['modelos']['dspy']['ic_validacao'])}) e o da Combined "
              f"({v(rb['modelos']['combined']['ic_validacao'])}) são negativos: pela regra da v7, as duas ficam sem views e a carteira é "
              "igual à do BL sem views (retorno ativo nulo, sem regressão possível)."]
             if rb["modelos"]["dspy"]["ic_validacao"] <= 0 and rb["modelos"]["combined"]["ic_validacao"] <= 0 else []), ""]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return "\n".join(md)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        print(rodar())
