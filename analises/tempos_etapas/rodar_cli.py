"""Tempo de cada comando do ciclo mensal de decisão pela CLI (2026-11-23).

Roda, um depois do outro e com a máquina parada, os comandos que um usuário rodaria
para gerar a carteira de um mês a partir do zero: update-data (macro, VIX, fatores),
train, regime, backtest e allocate. Usa `tempos_etapas.yaml` (cópia do oficial com
outro `nome`), então treina em `artefatos/tempos_etapas/` e grava em
`saidas/tempos_etapas/`, sem tocar em `artefatos/v6`.

O update-data grava snapshots novos em `data/raw/`, e o código de pesquisa (painel,
regime) lê sempre o snapshot mais recente da pasta. Por isso os arquivos novos saem
de `data/raw/` logo depois do comando (vão para `SNAPSHOTS_FORA`).
Grava `cli.jsonl` (um comando por linha). Uso (da raiz):
uv run python -m analises.tempos_etapas.rodar_cli <pasta para os snapshots novos>"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
CONFIG = AQUI / "tempos_etapas.yaml"
SAIDA = AQUI / "cli.jsonl"
DATA_RAW = RAIZ / "data" / "raw"
COMANDOS = [
    ("update-data (macro, VIX, fatores)", ["update-data", "--fontes", "macro", "vix", "fatores"]),
    ("train", ["train"]),
    ("regime", ["regime"]),
    ("backtest", ["backtest"]),
    ("allocate --mes 2026-05", ["allocate", "--mes", "2026-05"]),
]


def _arquivos() -> set[Path]:
    return {p for p in DATA_RAW.rglob("*") if p.is_file()}


def rodar(snapshots_fora: Path, comandos: list = COMANDOS) -> None:
    for rotulo, argumentos in comandos:
        antes = _arquivos()
        inicio = datetime.now().isoformat(timespec="seconds")
        t0 = time.perf_counter()
        proc = subprocess.run([sys.executable, "-m", "adda", "--config", str(CONFIG), *argumentos],
                              cwd=RAIZ, capture_output=True, text=True)
        segundos = round(time.perf_counter() - t0, 1)
        novos = sorted(_arquivos() - antes)
        for arquivo in novos:  # tira o snapshot novo de data/raw antes do próximo comando ler a pasta
            destino = snapshots_fora / arquivo.relative_to(DATA_RAW)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(arquivo, destino)
        for pasta in sorted({a.parent for a in novos}, key=lambda p: len(p.parts), reverse=True):
            if pasta != DATA_RAW and pasta.exists() and not any(pasta.iterdir()):
                pasta.rmdir()  # pasta criada pelo snapshot (ex.: data/raw/economatica_<data>/)
        registro ={"comando": rotulo, "inicio": inicio, "segundos": segundos, "codigo_saida": proc.returncode,
                    "snapshots_movidos": [str(a.relative_to(DATA_RAW)) for a in novos],
                    "saida_final": (proc.stdout + proc.stderr).strip().splitlines()[-3:]}
        with SAIDA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        print(f"{rotulo}: {segundos:.1f} s (código {proc.returncode})", flush=True)
        if proc.returncode != 0:
            print(proc.stdout[-2000:], proc.stderr[-2000:], sep="\n")
            break


if __name__ == "__main__":
    if len(sys.argv) > 2:  # só a importação da Economatica: <pasta fora> <pasta com os 5 CSVs> [--aceitar-divergencias]
        extras = sys.argv[3:]
        rodar(Path(sys.argv[1]), [(f"update-data (economatica{', ' + ' '.join(extras) if extras else ''})",
                                   ["update-data", "--fontes", "economatica", "--economatica-csv", sys.argv[2], *extras])])
    else:
        rodar(Path(sys.argv[1]))
