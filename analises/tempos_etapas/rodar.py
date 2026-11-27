"""Tabela do tempo de cada etapa do ADDA, da extração à alocação (2026-11-23).

Junta três fontes, sem rodar nada pesado:
- ciclo mensal de decisão pela CLI, medido de ponta a ponta (`rodar_cli.py` -> `cli.jsonl`;
  o detalhe por fonte da extração em `cli_etapas.jsonl`, cópia do cronômetro da CLI);
- amostra de 10 termos do Google Trends (`trends_amostra.py` -> `trends_amostra.jsonl`);
- ciclo de pesquisa, do registro da pesquisa (`relatorio/resultados/tempos_execucao.jsonl`):
  seleção da v6 (22/11), previsões dos vencedores, ablações e a rodada de tempo da LLM
  (rodada 99; a geração DSPy dessa rodada caiu por falta de crédito e o tempo vem do log,
  ver analises/geracao_llm/tempo_rodada.md).
Máquina: Darwin arm64, 10 CPUs, 16 GB de RAM. Gera resultado.md.
Uso (da raiz): uv run python -m analises.tempos_etapas.rodar"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from analises.tempos_etapas.rodar_cli import COMANDOS

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
REGISTRO = RAIZ / "relatorio" / "resultados" / "tempos_execucao.jsonl"
CONFIGURACAO = RAIZ / "artefatos" / "v6" / "configuracao.json"
N_TERMOS, PAUSA_MEDIA = 345, 3.0  # termos do Trends; pausa sorteada entre 2 e 4 s
DSPY_SEGUNDOS, DSPY_TENTATIVAS = 32 * 60 + 5, 52  # log da rodada 99: 13:17:41 -> 13:49:46
ECONOMATICA = "update-data (economatica, --aceitar-divergencias)"  # caminho completo (ver rodar_cli.py)
TENTATIVAS_OFICIAIS = {"structured": 37 + 40, "dspy": 31 + 30}  # analises/geracao_llm/resultado.md


def _ler(caminho: Path) -> pd.DataFrame:
    return pd.DataFrame([json.loads(l) for l in caminho.read_text(encoding="utf-8").splitlines() if l.strip()])


def _tempo(segundos: float) -> str:
    if segundos < 90:
        return f"{segundos:.1f} s".replace(".", ",")
    minutos = segundos / 60
    return f"{minutos:.1f} min".replace(".", ",") if minutos < 90 else f"{minutos / 60:.1f} h".replace(".", ",")


def rodar() -> str:
    cli = _ler(AQUI / "cli.jsonl").set_index("comando")["segundos"]
    etapas_cli = _ler(AQUI / "cli_etapas.jsonl").groupby("etapa")["segundos"].last()
    amostra = _ler(AQUI / "trends_amostra.jsonl")
    reg = _ler(REGISTRO)
    vencedores = {c: m["modelo"] for c, m in json.loads(CONFIGURACAO.read_text(encoding="utf-8"))["modelos"].items()}

    por_busca = amostra["segundos"].mean()
    trends_total = N_TERMOS * por_busca + (N_TERMOS - 1) * PAUSA_MEDIA
    por_grupo = amostra.groupby("grupo")["segundos"].mean()
    faixa = [N_TERMOS * por_grupo[g] + (N_TERMOS - 1) * PAUSA_MEDIA for g in ("menos buscados", "mais buscados")]

    selecao = reg[reg["etapa"].isin(["tuning", "repontuacao"]) & (reg["inicio"].str[:10] == "2026-11-22")]
    previsoes = reg[(reg["etapa"] == "previsoes_walk_forward")
                    & reg.apply(lambda r: vencedores.get(r.get("config")) == r.get("modelo"), axis=1)]
    previsoes = previsoes.groupby("config")["segundos"].median()
    ablacao = reg[reg["etapa"] == "ablacao_semente"].groupby("variante")["segundos"].agg(["count", "mean", "sum"])
    llm = reg[reg["etapa"].str.startswith("llm_") & (reg.get("rodada") == 99)].set_index("etapa")["segundos"]
    por_tentativa = {"structured": llm["llm_geracao"] / 90, "dspy": DSPY_SEGUNDOS / DSPY_TENTATIVAS}
    geracao_oficial = sum(TENTATIVAS_OFICIAIS[r] * por_tentativa[r] for r in por_tentativa) + 2 * llm["llm_mipro"]

    linhas = [
        ("Mensal", "Extração: macro (BCB/IBGE), VIX e fatores", _tempo(cli["update-data (macro, VIX, fatores)"]),
         f"macro {_tempo(etapas_cli['extracao_macro'])}, VIX {_tempo(etapas_cli['extracao_vix'])}, "
         f"fatores {_tempo(etapas_cli['extracao_fatores'])}; medido (`adda update-data`)"),
        ("Mensal", "Extração: Google Trends (345 termos, SerpApi)", f"≈ {_tempo(trends_total)}",
         f"estimado: {_tempo(por_busca)} por busca na amostra de 10 termos + 3 s de pausa; faixa "
         f"{_tempo(faixa[0])} (só termos pouco buscados) a {_tempo(faixa[1])} (só muito buscados)"),
        ("Mensal", "Extração: Economatica (importação e conferência do export)", _tempo(cli[ECONOMATICA]),
         f"medido (`adda update-data --fontes economatica`): conversão {_tempo(etapas_cli['extracao_economatica'])}, o resto é a "
         f"conferência e o universo; a exportação na Economatica é manual. O export de 23/11 foi recusado em "
         f"{_tempo(cli['update-data (economatica)'])} (sem o setor financeiro, ver `conferencia_economatica_2026-11-23.md`); "
         "o tempo do caminho completo é com `--aceitar-divergencias`, e fundamentos e cadastro regravados do snapshot"),
        ("Anual", "Treino dos modelos: 4 configurações × 5 blocos anuais × 10 sementes", _tempo(cli["train"]),
         "medido (`adda train`); retreino reproduz a v6 (maior diferença 2e-15)"),
        ("Uma vez", "Regime: ajuste do SJM (treino até dez/2021; todo mês só decodifica, dentro do allocate)", _tempo(cli["regime"]), "medido (`adda regime`)"),
        ("Mensal", "Carteira do mês + PDF (previsões, regime, BL)", _tempo(cli["allocate --mes 2026-05"]), "medido (`adda allocate`)"),
        ("Reprodução", "Backtest completo da avaliação (todas as estratégias, tabelas e figuras)", _tempo(cli["backtest"]),
         f"medido (`adda backtest`); BL de uma estratégia na janela ≈ "
         f"{_tempo(reg.loc[reg['etapa'] == 'backtest_bl', 'segundos'].median())}"),
        ("Pesquisa", "Geração de features: Structured", f"{_tempo(por_tentativa['structured'])} por tentativa",
         f"rodada de tempo: {_tempo(llm['llm_geracao'])} em 90 tentativas"),
        ("Pesquisa", "Geração de features: compilação MIPRO (DSPy)", _tempo(llm["llm_mipro"]), "rodada de tempo, por rodada"),
        ("Pesquisa", "Geração de features: DSPy", f"{_tempo(por_tentativa['dspy'])} por tentativa",
         f"rodada de tempo: ≈ {_tempo(DSPY_SEGUNDOS)} em 52 tentativas (log)"),
        ("Pesquisa", "Geração das 2 rodadas oficiais (138 tentativas + 2 MIPRO)", f"≈ {_tempo(geracao_oficial)}",
         "estimado: tentativas oficiais × tempo por tentativa + 2 compilações"),
        ("Pesquisa", "Seleção de modelo e hiperparâmetros (16 tunings + 4 repontuações)", _tempo(selecao["segundos"].sum()),
         "medido na seleção da v6 (22/11/2026)"),
        ("Pesquisa", "Previsões walk-forward dos 4 vencedores (5 blocos × 10 sementes)", _tempo(previsoes.sum()),
         ", ".join(f"{c} {_tempo(s)}" for c, s in previsoes.items())),
        *[("Pesquisa", f"Ablação do Trends ({v.replace('_', ' ')}, {int(a['count'])} sementes)", _tempo(a["sum"]),
           f"{_tempo(a['mean'])} por semente") for v, a in ablacao.iterrows()],
    ]
    md = ["# Tempo de cada etapa do ADDA", "",
          "Gerado por `rodar.py`. Máquina: MacBook (Apple Silicon, 10 CPUs, 16 GB de RAM). "
          "Ciclo de decisão mensal medido de ponta a ponta pela CLI em 23/11/2026, com a máquina parada; "
          "ciclo de pesquisa do registro de tempos da pesquisa.", "",
          "| Ciclo | Etapa | Tempo | Detalhe e origem |", "|---|---|---|---|",
          *[f"| {c} | {e} | {t} | {d} |" for c, e, t, d in linhas], "",
          f"Ciclo mensal: "
          f"{_tempo(cli['update-data (macro, VIX, fatores)'] + cli[ECONOMATICA] + cli['allocate --mes 2026-05'])} de máquina "
          f"(update-data de macro, VIX e fatores + importação da Economatica + allocate), mais ≈ {_tempo(trends_total)} "
          f"de coleta do Trends e a exportação manual da Economatica. Uma vez por ano, mais {_tempo(cli['train'])} de "
          f"treino. Comandos do ciclo de decisão em sequência (update-data, train, regime, backtest, allocate): "
          f"{_tempo(sum(cli[rotulo] for rotulo, _ in COMANDOS))}.", "",
          "Amostra do Trends:", "", "| Termo | Categoria | Grupo | Meses zerados no snapshot | Segundos |", "|---|---|---|---|---|",
          *[f"| {r.termo} | {r.categoria} | {r.grupo} | {r.fracao_zeros_snapshot:.1%} | {r.segundos:.1f} |".replace(".", ",")
            for r in amostra.itertuples()], ""]
    texto = "\n".join(md)
    (AQUI / "resultado.md").write_text(texto, encoding="utf-8")
    return texto


if __name__ == "__main__":
    print(rodar())
