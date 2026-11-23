"""Teste de anonimização (Orleans #121): as features geradas pela LLM podem
"saber" de que empresa ou de que época se trata?

1. Código das candidatas (manifest v3): só a parte EXECUTÁVEL (sem comentários
   nem docstrings, via ast) -- procura tickers e nomes de empresa do universo em
   textos literais e identificadores, e datas/anos escritos diretamente.
2. Prompts (base de conhecimento + instrução): o que a LLM vê de identificável.
Gera resultado.md e achados.csv. Uso (da raiz):
uv run python -m analises.anonimizacao.rodar"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pandas as pd

from data_extraction import config
from mega_brain import regeracao, structured_prompting

AQUI = Path(__file__).resolve().parent
PADRAO_DATA = re.compile(r"^(19|20)\d{2}([-/]\d{1,2}){0,2}$")


def _tokens_executaveis(code: str) -> list[str]:
    """Literais de texto, números e nomes do código executável (sem docstrings)."""
    arvore = ast.parse(code)
    docstrings = {
        id(no.body[0].value) for no in ast.walk(arvore)
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module, ast.ClassDef))
        and no.body and isinstance(no.body[0], ast.Expr) and isinstance(no.body[0].value, ast.Constant)
    }
    tokens = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.Constant) and id(no) not in docstrings and isinstance(no.value, (str, int, float)):
            tokens.append(str(no.value))
        elif isinstance(no, ast.Name):
            tokens.append(no.id)
        elif isinstance(no, ast.Attribute):
            tokens.append(no.attr)
    return tokens


def rodar() -> pd.DataFrame:
    universo = config.carregar_universo()
    tickers = {a.ticker.upper() for a in universo}
    empresas = {a.empresa.lower() for a in universo if len(a.empresa) >= 4}
    registros = [json.loads(l) for l in regeracao.MANIFEST_V3.read_text().splitlines() if l.strip()]

    achados = []
    for r in registros:
        for token in _tokens_executaveis(r["code"]):
            t = token.strip()
            if t.upper() in tickers:
                achados.append({"id": r["id"], "rota": r["rota"], "tipo": "ticker", "valor": t})
            elif t.lower() in empresas:
                achados.append({"id": r["id"], "rota": r["rota"], "tipo": "empresa", "valor": t})
            elif PADRAO_DATA.match(t) and not (t.isdigit() and int(t) < 1900):
                achados.append({"id": r["id"], "rota": r["rota"], "tipo": "data/ano", "valor": t})
    tabela = pd.DataFrame(achados, columns=["id", "rota", "tipo", "valor"])
    tabela.to_csv(AQUI / "achados.csv", index=False)

    prompt = structured_prompting.construir_prompt_sistema()
    no_prompt_tickers = sorted({t for t in tickers if re.search(rf"\b{re.escape(t)}\b", prompt)})
    no_prompt_empresas = sorted({a.empresa for a in universo if len(a.empresa) >= 4 and re.search(rf"\b{re.escape(a.empresa)}\b", prompt)})
    no_prompt_anos = sorted(set(re.findall(r"\b(?:19|20)\d{2}\b", prompt)))

    md = "\n".join([
        "# Teste de anonimização", "",
        f"## Código das candidatas ({len(registros)} no manifest v3, só a parte executável)", "",
        f"Achados: **{len(tabela)}** (tickers, nomes de empresa ou datas escritos diretamente no código)."
        + ("" if tabela.empty else "\n\n" + tabela.to_markdown(index=False)), "",
        "## O que a LLM vê nos prompts", "",
        f"- Tickers do universo citados: {', '.join(no_prompt_tickers) or 'nenhum'}",
        f"- Nomes de empresa citados: {', '.join(no_prompt_empresas) or 'nenhum'}",
        f"- Anos citados: {', '.join(no_prompt_anos) or 'nenhum'}",
        "- Nenhum dado (preço, retorno, Trends) é enviado à LLM: ela recebe o schema e o glossário e devolve código,",
        "  que roda sobre os dados localmente.", "",
    ])
    (AQUI / "resultado.md").write_text(md, encoding="utf-8")
    return tabela


if __name__ == "__main__":
    rodar()
    print((AQUI / "resultado.md").read_text())
