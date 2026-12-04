"""IC na amostra comum (c14): a vantagem da Baseline vem da amostra maior?

As configurações dos LLMs descartam ~39% dos ativos-mês com alvo (feature incompleta
mesmo após o ffill), contra 9% na Baseline. Amostra comum = ativos-mês em que a
Combined tem todas as features após o ffill e alvo definido (as linhas que o modelo
da Combined usa). Nela:
1. features (Tabela 6): média simples do IC médio e do Sharpe por configuração, na
   descoberta (2019–2021) e na avaliação (2022–mai/2026), com a mesma conta da
   Tabela 6 (`causa_raiz.t2`: feature crua normalizada, membros, sem ffill), só que
   com o alvo restrito à amostra comum;
2. modelo da Baseline (RF, Tabela 7): IC médio e t de Newey-West na validação
   (2016–2021) e na avaliação, (a) o modelo oficial pontuado só na amostra comum e
   (b) o RF retreinado só com as linhas da amostra comum.
Nada da v7 é alterado. Saída: resultado.md. Uso (da raiz):
uv run python -m analises.ic_amostra_comum.rodar"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd

from adda import configuracao as cfgmod
from analises.estabilidade_modelos.causa_raiz import t2
from mega_brain import consolidacao, painel, runner
from modelagem import avaliacao, dados, orquestracao, particao, tuning
from relatorio import tempos

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
CONFIG = RAIZ / "artefatos" / "v6" / "configuracao.json"  # modelos e features da v7
NOMES = {"baseline": "Baseline", "structured": "Structured", "dspy": "DSPy", "combined": "Combined"}
v = lambda x, c=4: f"{x:+.{c}f}".replace(".", ",").replace("+-", "−").replace("-", "−")  # noqa: E731


def _ic(prev: pd.Series, alvo: pd.Series) -> tuple[float, float, int]:
    r = avaliacao.avaliar_previsoes(prev, alvo)
    t, _, n = avaliacao.estatistica_t_ic(r.ic_mensal)
    return float(r.ic_medio), t, n


def rodar() -> str:
    cfgmod.aplicar(cfgmod.carregar())
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    configs = consolidacao.montar_configuracoes(CONFIG)
    oficial = json.loads(CONFIG.read_text(encoding="utf-8"))
    rf = oficial["modelos"]["baseline"]
    protocolo = oficial["protocolo"]

    X_comb = dados.montar_matriz_features(configs["combined"], panel)
    comum = X_comb.index[(X_comb.notna().all(axis=1) & alvo.notna()).to_numpy()]
    alvo_comum = alvo.where(alvo.index.isin(comum))
    X_base = dados.montar_matriz_features(configs["baseline"], panel)
    base_completa = int((X_base.notna().all(axis=1) & alvo.notna()).sum())
    dentro = int((X_base.loc[comum].notna().all(axis=1)).sum())

    # 1. features
    feats = []
    for c in NOMES:
        propria, na_comum = t2(configs, panel, alvo, c), t2(configs, panel, alvo_comum, c)
        feats.append((c, len(propria), propria, na_comum))

    # 2. modelo da Baseline
    janelas = {
        "Validação (2016–2021)": particao.gerar_janelas_walk_forward(X_base.index.get_level_values("data"), *tuning.JANELA_TUNING, treino_minimo_anos=2),
        "Avaliação (2022–mai/2026)": particao.gerar_janelas_walk_forward(panel.index.get_level_values("data"), *painel.JANELA_AVALIACAO),
    }
    X_base_comum = X_base.copy()
    X_base_comum.loc[~X_base.index.isin(comum)] = float("nan")  # linhas fora da amostra comum somem do treino e do teste
    modelo = []
    for nome, js in janelas.items():
        prev = orquestracao.prever_walk_forward(rf["modelo"], rf["params"], X_base, alvo, js, protocolo)
        prev_comum = orquestracao.prever_walk_forward(rf["modelo"], rf["params"], X_base_comum, alvo, js, protocolo)
        modelo.append((nome, _ic(prev, alvo), _ic(prev, alvo_comum), _ic(prev_comum, alvo_comum)))
    # conferência: amostra própria reproduz a Tabela 7 (+0,0132 e +0,0447)
    assert abs(modelo[0][1][0] - rf["ic_validacao"]) < 1e-9, modelo[0][1]

    md = ["# IC na amostra comum (c14)", "",
          "Gerado por `analises/ic_amostra_comum/rodar.py` (v7: features e modelos de `artefatos/v6`). Amostra comum = ativos-mês "
          "em que a Combined tem as 20 features após o ffill e alvo definido (as linhas do modelo da Combined).", "",
          f"- Linhas com alvo: {int(alvo.notna().sum())}; amostra comum: {len(comum)} "
          f"({100 * len(comum) / alvo.notna().sum():.1f}%)".replace(".", ",") + f"; Baseline completa (ffill) com alvo: {base_completa}. "
          f"Na amostra comum, a Baseline tem as 5 features (ffill) em {dentro} de {len(comum)} linhas.", "",
          "## 1. Features (Tabela 6 na amostra comum)", "",
          "Mesma conta da Tabela 6 (feature crua normalizada no mês, só membros, sem ffill), com o alvo restrito à amostra comum. "
          "Média simples entre as features, cada uma na direção em que foi escrita.", "",
          "| Configuração | Features | IC descoberta (Tab. 6) | IC descoberta (comum) | IC avaliação (Tab. 6) | IC avaliação (comum) "
          "| Sharpe descoberta (Tab. 6) | Sharpe descoberta (comum) | Sharpe avaliação (Tab. 6) | Sharpe avaliação (comum) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for c, k, p, q in feats:
        md.append(f"| {NOMES[c]} | {k} | {v(p['2019–2021'].mean(), 3)} | {v(q['2019–2021'].mean(), 3)} | {v(p['2022–2026'].mean(), 3)} | "
                  f"{v(q['2022–2026'].mean(), 3)} | {v(p['sharpe 2019–2021'].mean(), 2)} | {v(q['sharpe 2019–2021'].mean(), 2)} | "
                  f"{v(p['sharpe 2022–2026'].mean(), 2)} | {v(q['sharpe 2022–2026'].mean(), 2)} |")
    base = feats[0][3].set_index("id")
    md += ["", "Baseline por feature, na amostra comum:", "",
           "| id | IC descoberta | IC avaliação | Sharpe descoberta | Sharpe avaliação |", "|---|---|---|---|---|",
           *[f"| {i} | {v(r['2019–2021'], 3)} | {v(r['2022–2026'], 3)} | {v(r['sharpe 2019–2021'], 2)} | {v(r['sharpe 2022–2026'], 2)} |"
             for i, r in base.iterrows()],
          "", "## 2. Modelo da Baseline (RF, Tabela 7 na amostra comum)", "",
          f"RF com os hiperparâmetros escolhidos ({rf['params']}), protocolo v6 (alvo z, ensemble de 10 sementes). "
          "t de Newey-West com defasagens floor(4(n/100)^(2/9)), como na Tabela 7. (a) = modelo oficial, IC só nas linhas da amostra "
          "comum; (b) = RF retreinado só com as linhas da amostra comum.", "",
          "| Janela | Amostra própria: IC (t) | (a) Pontuado na comum: IC (t) | (b) Retreinado na comum: IC (t) | Meses |", "|---|---|---|---|---|"]
    for nome, p, a, b in modelo:
        md.append(f"| {nome} | {v(p[0])} ({v(p[1], 2)}) | {v(a[0])} ({v(a[1], 2)}) | {v(b[0])} ({v(b[1], 2)}) | {a[2]} |")
    md.append("")
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return "\n".join(md)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        print(rodar())
