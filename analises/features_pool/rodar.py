"""Composição do pool de features da LLM por tipo de dado e exemplos do Top-10 (2026-11-23).

Pool = as 120 candidatas aceitas nas rodadas oficiais 1 e 2 (`manifest_v3.jsonl`, rotas
Structured e DSPy); Top-10 = as features aprovadas da v6 (`artefatos/v6/features_aprovadas.json`).
Cada candidata é classificada pelas colunas do painel que o código usa (nomes entre aspas
ou acessados como atributo, e prefixos como 'trends_'): só Trends, Trends + outra fonte ou
sem Trends. Candidata sem nenhuma coluna detectada é listada para conferência manual.
Exemplos: a 1ª colocada do Top-10 de cada rota, com a justificativa gerada pela LLM e o IC e
o Sharpe na descoberta (2019–2021, membros do índice, alvo = excesso sobre o Ibovespa).
Gera resultado.md. Uso (da raiz): uv run python -m analises.features_pool.rodar"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from mega_brain import painel

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
MANIFEST = RAIZ / "mega_brain" / "candidates" / "manifest_v3.jsonl"
APROVADAS = RAIZ / "artefatos" / "v6" / "features_aprovadas.json"
ROTAS = {"structured": "Structured", "dspy": "DSPy"}
TIPOS = ["só Trends", "Trends + outra fonte", "sem Trends"]


def colunas_usadas(codigo: str, colunas: list[str]) -> set[str]:
    nomes = set(re.findall(r"['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]", codigo)) | set(re.findall(r"\.([a-z_][a-z0-9_]*)\b", codigo))
    usadas = {c for c in colunas if c in nomes}
    for prefixo in nomes - set(colunas):  # ex.: c.startswith('trends_')
        if len(prefixo) >= 4 and prefixo.endswith("_"):
            usadas |= {c for c in colunas if c.startswith(prefixo)}
    return usadas


def tipo(usadas: set[str]) -> str | None:
    trends = {c for c in usadas if c.startswith("trends_")}
    if not usadas:
        return None
    return "sem Trends" if not trends else ("só Trends" if trends == usadas else "Trends + outra fonte")


def rodar() -> str:
    colunas = list(painel.construir_painel().columns)
    pool = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]
    pool = [c for c in pool if c["rota"] in ROTAS]
    assert len(pool) == 120, len(pool)
    aprovadas = json.loads(APROVADAS.read_text(encoding="utf-8"))

    md = ["# Pool de features da LLM por tipo de dado", "",
          "Gerado por `rodar.py`. Tipo = colunas do painel que o código da candidata usa.", ""]
    sem_coluna, familias = [], {rota: Counter() for rota in ROTAS}
    for titulo, conjuntos in (("Pool das 120 candidatas aceitas (rodadas 1 e 2)", {r: [c for c in pool if c["rota"] == r] for r in ROTAS}),
                              ("Top-10 aprovado na v6", {r: aprovadas[r] for r in ROTAS})):
        md += [f"## {titulo}", "", "| Rota | " + " | ".join(TIPOS) + " | Total |", "|---|" + "---|" * (len(TIPOS) + 1)]
        for rota, candidatas in conjuntos.items():
            contagem = Counter()
            for c in candidatas:
                usadas = colunas_usadas(c["code"], colunas)
                t = tipo(usadas)
                if t is None:
                    sem_coluna.append((rota, c["id"]))
                    continue
                contagem[t] += 1
                if titulo.startswith("Pool"):
                    familias[rota].update({c2.split("_")[1] if c2.startswith("trends_") else "" for c2 in usadas} - {""})
            md.append(f"| {ROTAS[rota]} | " + " | ".join(str(contagem[t]) for t in TIPOS) + f" | {sum(contagem.values())} |")
        md.append("")
    md += ["Candidatas do pool que usam cada família do Trends (uma candidata pode usar várias):", "",
           "| Rota | ticker | empresa | setor | macro |", "|---|---|---|---|---|"]
    md += [f"| {ROTAS[r]} | " + " | ".join(str(familias[r][f]) for f in ("ticker", "empresa", "setor", "macro")) + " |" for r in ROTAS]
    md += ["", f"Sem coluna detectada (conferir à mão): {sem_coluna or 'nenhuma'}.", ""]

    md += ["## Exemplo: 1ª colocada do Top-10 de cada rota", ""]
    for rota, nome in ROTAS.items():
        f = aprovadas[rota][0]
        usadas = sorted(colunas_usadas(f["code"], colunas))
        md += [f"### {nome} (id {f['id']}, rodada {f['rodada']})", "",
               f"IC médio na descoberta: {f['ic_medio']:+.4f}; Sharpe na descoberta (carteira dólar-neutra com peso = "
               f"z-score da feature): {f['sharpe']:+.2f}. "
               f"Colunas usadas: {', '.join(f'`{c}`' for c in usadas)} ({tipo(set(usadas))}).", "",
               f"Justificativa gerada pela LLM: \"{f['justificativa']}\"", "", "```python", f["code"].strip(), "```", ""]
    texto = "\n".join(md)
    (AQUI / "resultado.md").write_text(texto, encoding="utf-8")
    return texto


if __name__ == "__main__":
    print(rodar())
