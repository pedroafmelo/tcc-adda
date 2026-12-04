"""Tempo do ciclo de decisão na v7: update-data (macro, VIX, fatores), train, regime,
backtest e allocate, em sequência e com a máquina parada (texto: 3,9 min, medido na v6).

Reaproveita `analises/tempos_etapas/rodar_cli.py` com a cópia da v7 (`config.yaml`, outro
`nome`): treina em artefatos/tempos_v7, grava em saidas/tempos_v7, não toca em artefatos/v6.
Os snapshots novos do update-data saem de data/raw/ para a pasta passada no argumento.
Grava cli.jsonl e resultado.md. Uso (da raiz):
uv run python -m analises.tempos_v7.rodar <pasta para os snapshots novos>"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from analises.tempos_etapas import rodar_cli

AQUI = Path(__file__).resolve().parent

if __name__ == "__main__":
    rodar_cli.CONFIG, rodar_cli.SAIDA = AQUI / "config.yaml", AQUI / "cli.jsonl"
    rodar_cli.SAIDA.unlink(missing_ok=True)
    rodar_cli.rodar(Path(sys.argv[1]))
    linhas = [json.loads(l) for l in rodar_cli.SAIDA.read_text(encoding="utf-8").splitlines()]
    assert all(l["codigo_saida"] == 0 for l in linhas) and len(linhas) == len(rodar_cli.COMANDOS), "algum comando falhou"
    total = sum(l["segundos"] for l in linhas)
    md = ["# Tempo do ciclo de decisão (v7)", "", "Gerado por `rodar.py`, com a máquina parada. Máquina: MacBook (Apple Silicon, 10 CPUs, 16 GB).", "",
          "| Comando | Segundos |", "|---|---|", *[f"| {l['comando']} | {l['segundos']:.1f} |".replace(".", ",") for l in linhas],
          f"| **Total** | **{total:.1f} s = {total / 60:.1f} min** |".replace(".", ","), ""]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
