"""Queda do IC das features fora da descoberta, por configuração (2026-11-26).

IC médio (Spearman mensal contra o alvo) das features de cada configuração da v6 (as mesmas da
v5) na janela da descoberta (2019–2021, a do IC gravado na geração) contra a avaliação
(2022–mai/2026). Mesma conta da T2 de `analises/estabilidade_modelos/causa_raiz.py`: feature
crua normalizada no mês, só membros, sem ffill. "Mantém o sinal" = o IC de 2022–26 tem o mesmo
sinal do da descoberta. Conferência: a coluna 2019–2021 bate com o IC gravado no manifest.

Saída: resultado.md e resultado.csv. Uso (da raiz): uv run python -m analises.ic_features.rodar"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from adda import configuracao as cfgmod
from analises.estabilidade_modelos.causa_raiz import t2
from mega_brain import consolidacao, painel, runner

AQUI = Path(__file__).resolve().parent
CONFIG_V6 = AQUI.parent.parent / "alocacao" / "resultados" / "versoes" / "v6_rede_calibrada" / "configuracao_final.json"
NOMES = {"baseline": "Baseline", "structured": "Structured", "dspy": "DSPy", "combined": "Combined"}


def _v(x: float) -> str:
    return f"{x:+.3f}".replace(".", ",")


def rodar() -> pd.DataFrame:
    cfgmod.aplicar(cfgmod.carregar())  # dados da v6
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    configs = consolidacao.montar_configuracoes(CONFIG_V6)
    por_feature = pd.concat([t2(configs, panel, alvo, c).assign(config=c) for c in NOMES], ignore_index=True)
    assert np.allclose(por_feature["2019–2021"], por_feature["ic_manifest"], atol=1e-9), "IC da descoberta não bate com o manifest"
    assert np.allclose(por_feature["sharpe 2019–2021"], por_feature["sharpe_manifest"], atol=1e-9), "Sharpe da descoberta não bate com o manifest"
    por_feature.to_csv(AQUI / "resultado.csv", index=False)

    def _linhas(desc: str, aval: str, fmt) -> list[str]:
        linhas = []
        for c, nome in NOMES.items():
            f = por_feature[por_feature.config == c]
            sinal = np.sign(f[desc])
            mantem = int((sinal == np.sign(f[aval])).sum())
            linhas.append(f"| {nome} | {len(f)} | {fmt(f[desc].mean())} | {fmt(f[aval].mean())} | "
                          f"{fmt(f[desc].abs().mean())} | {fmt((sinal * f[aval]).mean())} | {mantem} de {len(f)} |")
        return linhas

    sharpe = lambda x: f"{x:+.2f}".replace(".", ",")  # noqa: E731
    md = [
        "# IC das features: descoberta contra avaliação (v6)", "",
        "IC médio das features de cada configuração (média simples entre as features do IC médio mensal).",
        "Descoberta = 2019–2021 (o IC gravado na geração); avaliação = 2022–mai/2026. \"No sinal da descoberta\"",
        "multiplica o IC de cada feature pelo sinal que ela teve na descoberta (feature de IC negativo também é",
        "informativa; na média simples, inversões em sentidos opostos se cancelam). Por feature: `resultado.csv`.", "",
        "| Configuração | Features | IC descoberta | IC avaliação | IC descoberta, no sinal da descoberta "
        "| IC avaliação, no sinal da descoberta | Mantém o sinal |",
        "|---|---|---|---|---|---|---|", *_linhas("2019–2021", "2022–2026", _v), "",
        "## Sharpe", "",
        "Sharpe anualizado da carteira dólar-neutra das candidatas (`mega_brain.scoring.calcular_sharpe_carteira`:",
        "peso = z-score da feature / Σ|z| no mês, sobre o alvo = retorno excedente ao Ibovespa no mês seguinte; não é",
        "excesso ao CDI). É o Sharpe da nota de seleção (IC + Sharpe); a descoberta bate com o gravado no manifest.",
        "\"No sinal da descoberta\" usa o sinal do Sharpe de cada feature na descoberta.", "",
        "| Configuração | Features | Sharpe descoberta | Sharpe avaliação | Sharpe descoberta, no sinal da descoberta "
        "| Sharpe avaliação, no sinal da descoberta | Mantém o sinal |",
        "|---|---|---|---|---|---|---|", *_linhas("sharpe 2019–2021", "sharpe 2022–2026", sharpe), "",
    ]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return por_feature


if __name__ == "__main__":
    rodar()
    print((AQUI / "resultado.md").read_text())
