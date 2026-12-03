"""Gera `alocacao/resultados/avaliacao_final.md` a partir dos resultados guardados
em `alocacao/resultados/versoes/` (nenhum número digitado à mão).

Uso (da raiz): uv run python -m alocacao.avaliacao_final [versao]"""

from __future__ import annotations

import json
from pathlib import Path

RESULTADOS = Path(__file__).resolve().parent / "resultados"
VERSOES = RESULTADOS / "versoes"
CONFIGS = ("baseline", "structured", "dspy", "combined")
HISTORICO = [  # (versão, pasta com a BL Combined, o que mudou)
    ("v1", "v1_rede_sem_treino", "redes sem treino efetivo, views cruas"),
    ("v2", "v2_rede_treinada", "treino corrigido, views cruas"),
    ("v3", "v3_rede_treinada_calibrada", "+ views calibradas"),
    ("v4", "v4_rede_calibrada", "+ Black-Litterman corrigido"),
    ("v5", "v5_rede_calibrada", "+ só features invariantes à escala do SVI"),
    ("v6", "v6_rede_calibrada", "+ alvo z, early stopping, seleção com sementes, ensemble de 10"),
    ("v7", "v7_rede_calibrada", "+ volatilidade residual nas views (Grinold e Kahn)"),
]


def _n(valor: float | None, casas: int, sinal: bool = True) -> str:
    if valor is None:
        return "—"
    return f"{valor:{'+' if sinal else ''}.{casas}f}".replace(".", ",")


def _pct(valor: float | None) -> str:
    return "—" if valor is None else _n(100 * valor, 1) + "%"


def _ler(pasta: str) -> dict:
    return json.loads((VERSOES / pasta / "comparacao_run_backtest.json").read_text(encoding="utf-8"))


def _linha_carteira(nome: str, m: dict, holdout: dict | None) -> str:
    return (
        f"| {nome} | {_pct(m['acumulado_bruto'])} | {_pct(m['acumulado_liquido'])} | "
        f"{_n(m['sharpe_liquido'], 2) if m['sharpe_liquido'] is not None else '—'} | {_pct(m['max_drawdown'])} | "
        f"{_n(m['turnover_medio'], 2, sinal=False) if m['turnover_medio'] is not None else '—'} | "
        f"{_pct(holdout['acumulado_bruto']) if holdout else '—'} |"
    )


def gerar(versao: str = "v7", destino: Path = RESULTADOS / "avaliacao_final.md") -> str:
    final = _ler(f"{versao}_rede_calibrada")
    referencia = _ler(f"{versao}_sem_views_referencia")
    config = json.loads((VERSOES / f"{versao}_rede_calibrada" / "configuracao_final.json").read_text(encoding="utf-8"))
    holdout, holdout_ref = final["holdout_2025_2026"], referencia["holdout_2025_2026"]
    depois_v4 = versao != "v4"
    depois_v5 = versao not in ("v4", "v5")

    linhas = [
        f"# Avaliação final — configuração congelada ({versao})", "",
        "Janela de avaliação: jan/2022–mai/2026 (53 meses). Holdout reportado à parte: jan/2025–mai/2026.",
        "Nenhuma escolha de features, modelo, g ou teto usou essas janelas; as correções de método",
        "(calibração das views, correções do Black-Litterman) vieram depois de ver a v1"
        + (" e a regra de invariância à escala do SVI depois de ver a v4" if depois_v4 else "")
        + (" e o método de treino e seleção dos modelos (v6) depois de ver a v5" if depois_v5 else "") + " — ver",
        "`alocacao/resultados/versoes/` e as limitações abaixo. Custo: 20 bps por perna.", "",
        "## Configuração congelada", "",
        "| Config | Modelo | Hiperparâmetros | IC de validação (2016–2021) |", "|---|---|---|---|",
        *[f"| {c} | {config['modelos'][c]['modelo']} | {config['modelos'][c]['params']} | "
          f"{_n(config['modelos'][c]['ic_validacao'], 4)}{' (≤ 0: sem views)' if config['modelos'][c]['ic_validacao'] <= 0 else ''} |" for c in CONFIGS],
        "", "Features (Top-10 por rota): `mega_brain/candidates/consolidacao_v3.md`.", "",
        "## Qualidade das previsões (IC médio)", "",
        "| Config | Janela toda | Holdout 2025–26 |", "|---|---|---|",
        *[f"| {c} | {_n(final['qualidade_previsoes'][c]['janela_toda']['ic_medio'], 4)} | "
          f"{_n(final['qualidade_previsoes'][c]['holdout_2025_2026']['ic_medio'], 4)} |" for c in CONFIGS],
        "", "## Carteiras (com regime)", "",
        "| Estratégia | Acum. bruto | Acum. líquido | Sharpe líq. | Máx. drawdown | Turnover | Holdout bruto |",
        "|---|---|---|---|---|---|---|",
        *[_linha_carteira(f"BL {c}", final["estrategias"][f"{c}_com_regime"], holdout["estrategias"][f"{c}_com_regime"])
          for c in CONFIGS],
        _linha_carteira("**BL sem views (referência)**", referencia["estrategias"]["combined_com_regime"],
                        holdout_ref["estrategias"]["combined_com_regime"]),
        _linha_carteira("Ibovespa", final["ibovespa"], holdout["ibovespa"]),
        "", "## Histórico das versões (BL Combined, com regime)", "",
        "| Versão | O que mudou | Acum. bruto | Acum. líquido |", "|---|---|---|---|",
    ]
    for nome, pasta, mudanca in HISTORICO[: [h[0] for h in HISTORICO].index(versao) + 1]:
        m = _ler(pasta)["estrategias"]["combined_com_regime"]
        rotulo = f"{mudanca} (final)" if nome == versao else mudanca
        linhas.append(f"| {nome} | {rotulo} | {_pct(m['acumulado_bruto'])} | {_pct(m['acumulado_liquido'])} |")
    linhas += [
        "", "## Limitações a declarar", "",
        "- A janela de avaliação (inclusive o holdout) foi vista na v1, antes da calibração das views e das correções do BL; as correções foram escolhidas por propriedades teóricas (\"sem views = mercado\", rede supera chutar a média), não por retorno, e todas as versões são reportadas.",
        "- Seleção de modelo: árvores 18 pontos de grade, redes 12 (épocas pelo early stopping); nota dominada pelo Sharpe; o IC que calibra as views é o do ensemble de 10 sementes na validação 2016–2021, onde o modelo foi escolhido, e nas configs da LLM sobrepõe a janela de descoberta (2019–2021)."
        if depois_v5 else
        "- Seleção de modelo: grades de tamanhos diferentes (árvores 18, redes 36) e nota dominada pelo Sharpe; o IC que calibra as views é o máximo da grade e, nas configs da LLM, sobrepõe a janela de descoberta (2019–2021).",
        *(["- O método da v6 (alvo z do mês, early stopping, seleção com 3 sementes, ensemble de 10) foi decidido depois de ver a v5 em 2022+, com diagnóstico que também olhou 2022+ (`analises/estabilidade_modelos/`); a v6 é a oficial qualquer que fosse o resultado e a v5 é reportada como configuração inicial."]
          if depois_v5 else []),
        *(["- A volatilidade residual nas views de Grinold e Kahn (v7, como no livro; a v6 usava a total) foi adotada depois de ver as duas na janela de avaliação (análise de sensibilidade); mesmos modelos da v6 e a v6 é reportada."]
          if versao == "v7" else []),
        "- Variância da LLM entre rodadas (similaridade 0,24 (Structured) / 0,13 (DSPy) entre os Top-10 das rodadas).",
        "- Escala do Trends: só entram features invariantes à normalização do Google (regra adotada depois de ver a v4, decidida antes de rodar a v5; Top-10 refeito do mesmo pool); o ruído entre coletas (correlação 0,94–0,998) permanece."
        if depois_v4 else
        "- Escala do Trends normalizada pela janela inteira da coleta (look-ahead em features de nível) e ruído entre coletas (correlação 0,94–0,998).",
        "- Ação que sai da bolsa enquanto membro perde o último retorno; custo do 1º mês não cobrado; giro calculado sobre pesos-alvo (sem drift).",
        "",
    ]
    texto = "\n".join(linhas)
    destino.write_text(texto, encoding="utf-8")
    return texto


if __name__ == "__main__":
    import sys

    print(gerar(*sys.argv[1:2]))
