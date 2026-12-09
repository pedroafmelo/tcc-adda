"""Combined com regime (v7) e Ibovespa só nas carteiras formadas de jan/2022 a dez/2024 (2026-11-27).

Serve para pôr a v7 lado a lado com a versão da primeira etapa do TCC (relatório da primeira etapa, Tabela 19:
36 carteiras, jan/2022 a dez/2024), que está no commit f8aced4. Não roda a esteira: usa
- o retorno mensal bruto oficial da v7 (alocacao/resultados/versoes/v7_rede_calibrada/comparacao_run_backtest.json);
- os pesos de saidas/v7/backtest/pesos.csv (gerados por `uv run python -m adda backtest`, que o
  teste de reprodução confere contra o oficial) só para o giro e o custo.

Convenção de datas (a mesma do backtest): a chave t é o mês de decisão; a carteira é formada com
dados até o fim de t e o retorno vai do fim de t ao fim de t+1. Logo, as decisões de jan/2022 a
dez/2024 cobrem os retornos de fev/2022 a jan/2025. O 1º mês não paga custo (giro NaN -> 0), como
no backtest.

Custo: a v7 cobra 20 bps em cada perna (custo = 2 x giro de uma perna x 20 bps). A versão de f8aced4
cobrava 20 bps sobre metade do giro de duas pernas (= 20 bps numa perna só, metade do custo da v7);
as duas convenções saem aqui.

Saída: resultado.md. Uso (da raiz): uv run python -m analises.versoes_janela_2022_2024.rodar"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
OFICIAL = RAIZ / "alocacao" / "resultados" / "versoes" / "v7_rede_calibrada" / "comparacao_run_backtest.json"
PESOS = RAIZ / "saidas" / "v7" / "backtest" / "pesos.csv"
COMMIT_ETAPA1 = "f8aced4"  # versão da Tabela 19 do relatório da primeira etapa
ESTRATEGIA = "combined_com_regime"
INICIO, FIM = "2022-01-01", "2024-12-01"
CUSTO_BPS = 0.0020


def _acumulado(serie: pd.Series) -> float:
    return float((1 + serie).prod() - 1)


def _serie(retorno_mensal: dict) -> pd.Series:
    return pd.Series(retorno_mensal).rename(index=pd.Timestamp).sort_index()


def _giro_uma_perna(estrategia: str) -> pd.Series:
    if not PESOS.exists():
        raise FileNotFoundError(f"{PESOS} não existe: rode `uv run python -m adda backtest` antes.")
    pesos = pd.read_csv(PESOS, parse_dates=["data"])
    largo = pesos[pesos["estrategia"] == estrategia].pivot(index="data", columns="ativo", values="peso").fillna(0.0)
    return largo.diff().abs().sum(axis=1, min_count=1) / 2  # mesma conta de alocacao.backtest.turnover_mensal


def _etapa1() -> dict:
    texto = subprocess.run(["git", "show", f"{COMMIT_ETAPA1}:alocacao/resultados/comparacao_run_backtest.json"],
                           cwd=RAIZ, capture_output=True, text=True, check=True).stdout
    return json.loads(texto)


def rodar() -> dict:
    oficial = json.loads(OFICIAL.read_text(encoding="utf-8"))
    bruto = _serie(oficial["estrategias"][ESTRATEGIA]["retorno_mensal"])
    ibov = _serie(oficial["ibovespa"]["retorno_mensal"])
    giro = _giro_uma_perna(ESTRATEGIA).reindex(bruto.index)
    liquido_v7 = bruto - 2 * giro.fillna(0.0) * CUSTO_BPS
    liquido_etapa1 = bruto - giro.fillna(0.0) * CUSTO_BPS

    # autoconferência: na janela inteira (53 meses) os pesos e o bruto arredondado reproduzem o oficial
    m = oficial["estrategias"][ESTRATEGIA]
    assert len(bruto) == 53 and abs(_acumulado(liquido_v7) - m["acumulado_liquido"]) < 1e-5
    assert abs(giro.mean() - m["turnover_medio"]) < 1e-9

    janela = slice(INICIO, FIM)
    assert len(bruto.loc[janela]) == 36
    etapa1 = _etapa1()
    ibov_etapa1 = _serie(etapa1["ibovespa"]["retorno_mensal"])
    c1 = etapa1["estrategias"][ESTRATEGIA]
    assert list(ibov_etapa1.index) == list(ibov.loc[janela].index)  # mesmas 36 chaves de decisão

    r = {
        "bruto": _acumulado(bruto.loc[janela]),
        "liquido_v7": _acumulado(liquido_v7.loc[janela]),
        "liquido_conv_etapa1": _acumulado(liquido_etapa1.loc[janela]),
        "giro_uma_perna": float(giro.loc[janela].mean()),
        "ibov": _acumulado(ibov.loc[janela]),
        "ibov_etapa1": _acumulado(ibov_etapa1),
        "dif_max_ibov_mensal": float((ibov.loc[janela] - ibov_etapa1).abs().max()),
        "etapa1": c1,
    }

    p = lambda x: f"{x:+.2%}".replace(".", ",")  # noqa: E731
    n = lambda x, d=2: f"{x:.{d}f}".replace(".", ",")  # noqa: E731
    md = [
        "# Combined com regime e Ibovespa nas carteiras de jan/2022 a dez/2024", "",
        "Gerado por `analises/versoes_janela_2022_2024/rodar.py`. Retorno bruto mensal oficial da v7 "
        "(`alocacao/resultados/versoes/v7_rede_calibrada/comparacao_run_backtest.json`); giro a partir de "
        "`saidas/v7/backtest/pesos.csv`. Nada da esteira foi rodado.", "",
        "Convenção: 36 meses de decisão (jan/2022 a dez/2024); cada carteira rende do fim do mês de decisão ao "
        "fim do mês seguinte, então os retornos vão de fev/2022 a jan/2025. É a mesma convenção da Tabela 19 "
        f"(commit `{COMMIT_ETAPA1}`): mesmas 36 chaves, e o Ibovespa mês a mês "
        + ("é idêntico nas duas." if r["dif_max_ibov_mensal"] == 0 else f"difere no máximo {r['dif_max_ibov_mensal']:.1e}."), "",
        "| | v7 (oficial) | Tabela 19 (`" + COMMIT_ETAPA1 + "`) |", "|---|---|---|",
        f"| Combined com regime, acumulado bruto | {p(r['bruto'])} | {p(c1['acumulado_bruto'])} |",
        f"| Combined com regime, acumulado líquido, 20 bps em cada perna (convenção da v7) | {p(r['liquido_v7'])} | — (o JSON de `{COMMIT_ETAPA1}` não guarda o giro mês a mês) |",
        f"| Combined com regime, acumulado líquido, 20 bps numa perna (convenção da Tabela 19) | {p(r['liquido_conv_etapa1'])} | {p(c1['acumulado_liquido'])} |",
        f"| Giro médio de uma perna | {n(r['giro_uma_perna'])} | {n(c1['turnover_medio'] / 2)} |",
        f"| Giro médio de duas pernas (Σ\\|Δw\\|, o \"1,38\" da Tabela 19) | {n(2 * r['giro_uma_perna'])} | {n(c1['turnover_medio'])} |",
        f"| Ibovespa, acumulado | {p(r['ibov'])} | {p(r['ibov_etapa1'])} |", "",
        "O 1º mês (jan/2022) não paga custo nas duas versões. A Tabela 19 cobrava 20 bps sobre metade do giro de "
        "duas pernas, isto é, metade do custo que a v7 cobra; a linha \"numa perna\" refaz a v7 com essa regra.",
    ]
    (AQUI / "resultado.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return r


if __name__ == "__main__":
    for k, v in rodar().items():
        if k != "etapa1":
            print(k, v)
