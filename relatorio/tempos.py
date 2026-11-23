"""Cronômetro das etapas da esteira: cada execução bem-sucedida de uma etapa
vira uma linha em `relatorio/resultados/tempos_execucao.jsonl` (etapa,
detalhes, início, segundos, máquina). Etapa que falha não é gravada.

Uso: `with cronometro("tuning", config=nome, modelo=m): ...` ou como decorador
`@cronometro("painel")`. Resumo (da raiz): uv run python -m relatorio.tempos"""

from __future__ import annotations

import json
import os
import platform
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

ARQUIVO = Path(__file__).resolve().parent / "resultados" / "tempos_execucao.jsonl"


def _maquina() -> str:
    try:
        ram = f", {os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30:.0f} GB RAM"
    except (ValueError, OSError, AttributeError):
        ram = ""
    return f"{platform.system()} {platform.machine()}, {os.cpu_count()} CPUs{ram}"


MAQUINA = _maquina()


def _gravar(registro: dict) -> None:
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    with ARQUIVO.open("a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")


@contextmanager
def cronometro(etapa: str, **detalhes):
    quando = datetime.now().isoformat(timespec="seconds")
    inicio = time.perf_counter()
    yield
    _gravar({"etapa": etapa, **detalhes, "inicio": quando,
             "segundos": round(time.perf_counter() - inicio, 3), "maquina": MAQUINA})


def resumir() -> pd.DataFrame:
    """Execuções, média e total (s) por etapa e pelos detalhes config/modelo/rota."""
    linhas = pd.DataFrame([json.loads(l) for l in ARQUIVO.read_text(encoding="utf-8").splitlines() if l.strip()])
    chaves = ["etapa"] + [c for c in ("config", "modelo", "rota") if c in linhas]
    return (
        linhas.fillna({c: "" for c in chaves}).groupby(chaves)["segundos"]
        .agg(execucoes="count", media_s="mean", total_s="sum").reset_index()
    )


if __name__ == "__main__":
    print(resumir().to_string(index=False))
