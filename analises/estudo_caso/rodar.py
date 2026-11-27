"""Estudo de caso: a carteira do mês de decisão set/2022, mês de estresse (2026-11-23).

Mesma saída do `adda allocate --mes 2022-09` (Combined com regime, a configuração do
allocate; carteira válida para out/2022): `carteira.json` e `relatorio.pdf`, mais
`resultado.md` com regime, δ, os ativos que mais se afastaram do Ibovespa (peso, Π, Q e
Q − Π = IC · σ · z) e as entradas e saídas contra o mês anterior. Π e Q em retorno mensal.
Uso (da raiz): uv run python -m analises.estudo_caso.rodar"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from adda import alocar, configuracao
from relatorio import mensal

AQUI = Path(__file__).resolve().parent
MES = "2022-09"
N = 10


def _pct(v: float, casas: int = 2) -> str:
    return f"{100 * v:+.{casas}f}%".replace(".", ",")


def rodar() -> str:
    cfg = configuracao.carregar()
    a = alocar.calcular(cfg, MES)
    r = a.atual
    (AQUI / "carteira.json").write_text(json.dumps(alocar.para_json(a), ensure_ascii=False, indent=2), encoding="utf-8")
    mensal.gerar_pdf(a, AQUI / "relatorio.pdf")

    tabela = pd.DataFrame({"peso": r.pesos, "ibov": r.pesos_mercado, "pi": r.pi, "q": r.views}).fillna({"peso": 0.0, "ibov": 0.0})
    tabela["ativo_menos_ibov"] = tabela["peso"] - tabela["ibov"]
    tabela["q_menos_pi"] = tabela["q"] - tabela["pi"]
    destaque = tabela.reindex(tabela["ativo_menos_ibov"].abs().sort_values(ascending=False).index[:N])
    ativos = tabela[tabela["peso"] > 1e-6]

    md = [f"# Estudo de caso: decisão de {MES} (carteira de out/2022)", "",
          "Gerado por `rodar.py`; mesma carteira do `adda allocate --mes 2022-09` e da linha do backtest.", "",
          f"- Configuração: {a.configuracao}, com regime. Regime do mês: {'estresse' if r.regime == 1 else 'calmo'} "
          f"(fator g = {r.fator:g}: δ e Ω multiplicados por {r.fator:g}).",
          f"- δ implícito {r.delta_implicito:.2f}".replace(".", ",") + f"; δ usado {r.delta:.2f}".replace(".", ",")
          + (" (contingência)" if r.contingencia else "") + f"; δ efetivo no otimizador = δ · g = {r.delta * r.fator:.2f}".replace(".", ",") + ".",
          f"- IC de validação usado na calibração das views: {r.ic:+.4f}".replace(".", ",") + f"; views em {len(r.views)} ativos.",
          f"- Carteira com {len(ativos)} ativos; Ibovespa renormalizado entre os investíveis com {int((tabela['ibov'] > 0).sum())}.",
          f"- Excluídos por liquidez: {', '.join(r.excluidos_liquidez) or 'nenhum'}; por histórico curto: "
          f"{', '.join(r.excluidos_historico) or 'nenhum'}.", "",
          f"## Os {N} ativos mais afastados do Ibovespa", "",
          "| Ativo | Peso na carteira | Peso no Ibovespa | Diferença | Π (prior) | Q (view) | Q − Π |", "|---|---|---|---|---|---|---|"]
    md += [f"| {ativo} | {_pct(l.peso, 1)} | {_pct(l.ibov, 1)} | {_pct(l.ativo_menos_ibov, 1)} | {_pct(l.pi)} | "
           f"{'—' if pd.isna(l.q) else _pct(l.q)} | {'—' if pd.isna(l.q_menos_pi) else _pct(l.q_menos_pi)} |"
           for ativo, l in destaque.iterrows()]
    m = a.mudancas
    md += ["", "## Mudanças contra a carteira de ago/2022", "",
           f"- Entradas: {', '.join(m.get('entradas', [])) or 'nenhuma'}.",
           f"- Saídas: {', '.join(m.get('saidas', [])) or 'nenhuma'}.", "",
           "## Avisos do allocate", "", *[f"- {aviso}" for aviso in a.avisos], ""]
    texto = "\n".join(md)
    (AQUI / "resultado.md").write_text(texto, encoding="utf-8")
    return texto


if __name__ == "__main__":
    print(rodar())
