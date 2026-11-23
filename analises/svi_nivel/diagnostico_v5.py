"""Diagnóstico (não muda a configuração congelada): por que a Combined da v5
ficou abaixo da v4? Separa o efeito das features (Top-10 v4 x v5) do efeito do
modelo escolhido (LSTM da v4 x GRU da v5) e mede a variação pela semente do
treino (a oficial, 42, e mais 10). A carteira usa o MESMO IC de calibração para todos
(o da v5), então as diferenças vêm só das previsões.
Uso (da raiz): uv run python -m analises.svi_nivel.diagnostico_v5"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd

from analises.ablacao import trends
from alocacao import previsoes_finais
from mega_brain import painel, runner
from relatorio import tempos

AQUI = Path(__file__).resolve().parent
RESULTADOS = AQUI.parent.parent / "modelagem" / "resultados"
SEMENTES = [42, *range(10)]  # 42 = semente oficial


def _config(features_de: str, modelo_de: str, semente: int, pasta: Path) -> Path:
    base = json.loads((RESULTADOS / f"configuracao_final_{features_de}.json").read_text())
    modelo = json.loads((RESULTADOS / f"configuracao_final_{modelo_de}.json").read_text())
    base["modelos"] = {"combined": {**modelo["modelos"]["combined"]}}
    base["modelos"]["combined"]["params"] = {**base["modelos"]["combined"]["params"], "seed": semente}
    caminho = pasta / f"f{features_de}_m{modelo_de}_s{semente}.json"
    caminho.write_text(json.dumps(base))
    return caminho


def rodar() -> pd.DataFrame:
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    ic_v5 = json.loads((RESULTADOS / "configuracao_final_v5.json").read_text())["modelos"]["combined"]["ic_validacao"]
    trends.ic_congelado = lambda: ic_v5  # o JSON vivo pode ser o da v6
    linhas = []
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # diagnóstico não entra no registro de tempos
        for features_de in ("v4", "v5"):
            for modelo_de in ("v4", "v5"):
                for semente in SEMENTES:
                    caminho = _config(features_de, modelo_de, semente, Path(tmp))
                    previsoes = previsoes_finais.gerar_previsoes(panel, caminho=caminho)["combined"]
                    m = trends.avaliar(previsoes, panel, alvo)
                    linhas.append({"features": features_de, "modelo": modelo_de, "semente": semente, **m})
                    print(features_de, modelo_de, semente, round(m["ic_medio"], 4), round(m["acumulado_liquido"], 3), flush=True)
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(AQUI / "diagnostico_v5.csv", index=False)

    nome = {"v4": "LSTM da v4", "v5": "GRU da v5"}
    v = lambda x, fmt: format(x, fmt).replace(".", ",")  # noqa: E731
    md = [
        "# Diagnóstico da Combined v5 (não muda a configuração congelada)", "",
        "Features (Top-10 v4 x v5) x modelo (hiperparâmetros escolhidos na v4 x na v5), 11 sementes de treino (42 = a oficial, mais 0–9).",
        f"Carteira BL com regime e o mesmo IC de calibração para todos ({v(trends.ic_congelado(), '.4f')}). ", "",
        "| Features | Modelo | IC semente 42 | IC médio (média ± desvio nas sementes) | sementes com IC > 0 | Acum. líquido (média; mín.–máx.) |",
        "|---|---|---|---|---|---|",
    ]
    for (f, m), g in tabela.groupby(["features", "modelo"]):
        md.append(
            f"| {f} | {nome[m]} | {v(g.set_index('semente').ic_medio[42], '+.4f')} | {v(g.ic_medio.mean(), '+.4f')} ± {v(g.ic_medio.std(ddof=1), '.4f')} | {(g.ic_medio > 0).sum()}/{len(g)} | "
            f"{v(100 * g.acumulado_liquido.mean(), '+.1f')}% ({v(100 * g.acumulado_liquido.min(), '+.1f')}% a {v(100 * g.acumulado_liquido.max(), '+.1f')}%) |"
        )
    (AQUI / "diagnostico_v5.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return tabela


if __name__ == "__main__":
    rodar()
    print((AQUI / "diagnostico_v5.md").read_text())
