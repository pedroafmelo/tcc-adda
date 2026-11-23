"""Ablação do regime: o SJM reajustado SEM a variação da busca por "crise"
(delta_trends_crise), com os mesmos hiperparâmetros (2 estados, lambda = 5,
max_feats = 4). A carteira da Combined (versão final) é avaliada com o regime original,
com o regime sem atenção e sem regime."""

from __future__ import annotations

import json
from pathlib import Path

from ablacao import trends
from alocacao import previsoes_finais
from mega_brain import painel, runner
from regime import executar

REGIME_SEM_CRISE = Path(__file__).resolve().parent.parent / "regime" / "resultados_sem_crise"
SAIDA = trends.RESULTADOS / "regime_sem_crise.json"


def _estados(pasta: Path) -> dict:
    return json.loads((pasta / "regime_final.json").read_text(encoding="utf-8"))


def rodar() -> dict:
    executar.rodar_tudo(REGIME_SEM_CRISE, excluir=["delta_trends_crise"])
    panel_base = painel.construir_painel()
    alvo = runner.calcular_alvo(panel_base)
    previsoes = previsoes_finais.gerar_previsoes(panel_base, apenas=[trends.CONFIG])[trends.CONFIG]

    original, sem_crise = _estados(trends.REGIME_V2), _estados(REGIME_SEM_CRISE)
    online_o, online_s = original["regime_avaliacao_online"], sem_crise["regime_avaliacao_online"]
    resultado = {
        "carteira": {
            "regime_original": trends.avaliar(previsoes, panel_base, alvo, trends.REGIME_V2),
            "regime_sem_crise": trends.avaliar(previsoes, panel_base, alvo, REGIME_SEM_CRISE),
            "sem_regime": trends.avaliar(previsoes, panel_base, alvo, com_regime=False),
        },
        "meses_em_estresse": {
            "regime_original": sorted(d for d, e in online_o.items() if e == 1),
            "regime_sem_crise": sorted(d for d, e in online_s.items() if e == 1),
        },
        "meses_que_mudaram": sorted(d for d in online_o if online_o[d] != online_s.get(d)),
        "feat_weights": {"regime_original": original["feat_weights"], "regime_sem_crise": sem_crise["feat_weights"]},
    }
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    return resultado


if __name__ == "__main__":
    r = rodar()
    for nome, m in r["carteira"].items():
        print(nome, {k: round(v, 4) for k, v in m.items()})
    print("meses que mudaram de estado:", r["meses_que_mudaram"])
    print("estresse original:", r["meses_em_estresse"]["regime_original"])
    print("estresse sem crise:", r["meses_em_estresse"]["regime_sem_crise"])
