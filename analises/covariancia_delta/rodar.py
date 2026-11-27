"""Covariância e aversão ao risco do Black-Litterman, mês a mês, na janela de avaliação (2026-11-27).

Dá fonte a números citados no texto que não tinham arquivo: a intensidade de Ledoit-Wolf
(a_t), o δ implícito no Ibovespa (antes da contingência), o tamanho do universo investível e
quantos autovalores da correlação par a par ficam abaixo do piso (quando a projeção positiva
semidefinida é acionada). Só chama as funções de `alocacao/covariancia.py`; nada é reestimado.

Saída: resultado.md e resultado.csv. Uso (da raiz): uv run python -m analises.covariancia_delta.rodar"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from adda import configuracao
from alocacao import covariancia
from mega_brain import painel
from relatorio import tabelas, tempos

AQUI = Path(__file__).resolve().parent


def rodar() -> pd.DataFrame:
    cfg = configuracao.carregar()
    configuracao.aplicar(cfg)
    panel, ibov, p = painel.construir_painel(), painel.carregar_ibovespa(), cfg.alocacao
    retorno = covariancia.retorno_realizado(panel, p.volume_minimo)
    linhas = []
    for data in pd.date_range(*cfg.treino["janela_avaliacao"], freq="MS"):
        membros = covariancia.membros_investiveis(panel, retorno, data, p.historico_minimo_meses)
        historico = retorno[retorno.index.get_level_values("data") < data].unstack("ativo")[membros]
        janela = historico.iloc[-covariancia.JANELA_LEDOIT_WOLF:].dropna(axis=1)
        par = historico.cov().values
        desvio = np.sqrt(np.diag(par))
        autovalores = np.linalg.eigvalsh(par / np.outer(desvio, desvio))
        sigma = covariancia.matriz_covariancia(retorno, panel, data, p.historico_minimo_meses)
        _, delta, contingencia = covariancia.delta_mercado_detalhado(ibov, panel, data, p.delta_contingencia)
        linhas.append({"mes": f"{data:%Y-%m}", "investiveis": len(membros), "a_ledoit_wolf": covariancia.intensidade_ledoit_wolf(janela),
                       "ativos_na_janela_lw": janela.shape[1], "autovalores_abaixo_do_piso": int((autovalores < covariancia.PISO_AUTOVALOR).sum()),
                       "menor_autovalor_par_a_par": autovalores.min(), "menor_autovalor_sigma_final": np.linalg.eigvalsh(sigma.values).min(),
                       "delta_implicito": delta, "contingencia": contingencia})
    t = pd.DataFrame(linhas)
    assert (t["menor_autovalor_sigma_final"] > 0).all(), "Σ final deveria ser positiva definida em todos os meses"
    t.to_csv(AQUI / "resultado.csv", index=False)

    def faixa(coluna, casas):
        s = t[coluna]
        return (f"de {tabelas.num(s.min(), casas, sinal=False)} ({t.loc[s.idxmin(), 'mes']}) a "
                f"{tabelas.num(s.max(), casas, sinal=False)} ({t.loc[s.idxmax(), 'mes']}), média {tabelas.num(s.mean(), casas, sinal=False)}")

    md = [f"# Covariância e δ do Black-Litterman por mês (v6, {t['mes'].iloc[0]} a {t['mes'].iloc[-1]}, {len(t)} meses)", "",
          "Gerado por `analises/covariancia_delta/rodar.py` com as funções de `alocacao/covariancia.py`. Mês a mês em `resultado.csv`.", "",
          f"- **Universo investível:** {faixa('investiveis', 0)}.",
          f"- **Intensidade de Ledoit-Wolf (a_t):** {faixa('a_ledoit_wolf', 4)}. Estimada nos últimos "
          f"{covariancia.JANELA_LEDOIT_WOLF} meses, com os ativos sem retorno faltante na janela ({faixa('ativos_na_janela_lw', 0)}).",
          f"- **δ implícito no Ibovespa:** {faixa('delta_implicito', 4)}. Negativo em {int((t['delta_implicito'] <= 0).sum())} de {len(t)} meses; "
          f"a contingência (δ = {tabelas.num(p.delta_contingencia, 1, sinal=False)}) entrou em {int(t['contingencia'].sum())}.",
          f"- **Correlação par a par antes da correção:** {faixa('autovalores_abaixo_do_piso', 0)} autovalores abaixo do piso "
          f"({covariancia.PISO_AUTOVALOR:g}); a projeção foi acionada em {int((t['autovalores_abaixo_do_piso'] > 0).sum())} de {len(t)} meses. "
          f"Menor autovalor da Σ final (depois da projeção e do encolhimento): {t['menor_autovalor_sigma_final'].min():.2e}.", ""]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return t


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        rodar()
    print((AQUI / "resultado.md").read_text())
