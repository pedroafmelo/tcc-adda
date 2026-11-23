"""Registro da geração de features por LLM (Orleans #61): tentativas, aceitas e
motivos de rejeição por rota/rodada, tokens e custo, e o desempenho de descoberta
das aceitas. Gera resultado.md.

Fontes: mega_brain/candidates/manifest_v3.jsonl (aceitas), custos_v3.jsonl
(tokens/custo por chamada) e tentativas.csv nesta pasta -- uma linha por tentativa
REJEITADA, extraída uma única vez dos logs das rodadas (2026-11-21), que não
ficam versionados. Uso (da raiz):
uv run python -m analises.geracao_llm.rodar [--extrair-logs PASTA]"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from mega_brain import regeracao, structured_prompting

AQUI = Path(__file__).resolve().parent
PRECO_ENTRADA, PRECO_SAIDA = 2.0, 10.0  # US$ por milhão de tokens (claude-sonnet-5, tabela da Anthropic)
MOTIVOS = [
    ("cobertura", "cobertura menor"),
    ("redundância", "correlação superior"),
    ("look-ahead", "look-ahead"),
    ("erro de execução", "erro ao executar"),
]


def extrair_logs(pasta: Path) -> pd.DataFrame:
    linhas = []
    padrao = re.compile(r"\[(structured|dspy) r(\d+) tentativa (\d+)\] rejeitada na validação: (.*)")
    for log in sorted(pasta.glob("rodada*.log")):
        for texto in log.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = padrao.search(texto)
            if m:
                motivo = next((nome for nome, chave in MOTIVOS if chave in m.group(4)), "outro")
                linhas.append({"rota": m.group(1), "rodada": int(m.group(2)), "motivo": motivo, "mensagem": m.group(4)[:160]})
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(AQUI / "tentativas.csv", index=False)
    return tabela


def rodar() -> str:
    manifest = pd.DataFrame([json.loads(l) for l in regeracao.MANIFEST_V3.read_text().splitlines() if l.strip()])
    manifest = manifest[manifest["rota"] != "baseline"]
    custos = pd.DataFrame([json.loads(l) for l in regeracao.CUSTOS_V3.read_text().splitlines() if l.strip()])
    rejeitadas = pd.read_csv(AQUI / "tentativas.csv")

    linhas = []
    for (rota, rodada), aceitas in manifest.groupby(["rota", "rodada"]):
        rej = rejeitadas[(rejeitadas["rota"] == rota) & (rejeitadas["rodada"] == rodada)]
        c = custos[(custos["rota"] == rota) & (custos["rodada"] == rodada)]
        estimado = (c["input_tokens"] * PRECO_ENTRADA + c["output_tokens"] * PRECO_SAIDA).sum() / 1e6
        informado = c["custo_usd"].fillna(0).sum()
        linhas.append({
            "rota": rota, "rodada": int(rodada), "tentativas": len(aceitas) + len(rej), "aceitas": len(aceitas),
            **{f"rej. {nome}": int((rej["motivo"] == nome).sum()) for nome, _ in MOTIVOS},
            "chamadas LLM": len(c), "tokens entrada": int(c["input_tokens"].sum()), "tokens saída": int(c["output_tokens"].sum()),
            "custo US$": informado if informado > 0 else estimado,
            "IC médio (aceitas)": aceitas["ic_medio"].mean(), "Sharpe médio (aceitas)": aceitas["sharpe"].mean(),
        })
    tabela = pd.DataFrame(linhas)
    num = lambda v, casas=2: f"{v:.{casas}f}".replace(".", ",")
    cab = "| " + " | ".join(tabela.columns) + " |"
    corpo = []
    for l in tabela.to_dict("records"):
        corpo.append("| " + " | ".join(
            num(v, 4) if k.startswith("IC") else (num(v, 3) if k.startswith("Sharpe") else (num(v) if k == "custo US$" else str(v)))
            for k, v in l.items()) + " |")
    md = "\n".join([
        "# Geração de features por LLM — registro", "",
        f"Modelo: `{structured_prompting.MODELO}` (API da Anthropic) nas duas rotas; execução em 21/11/2026.",
        "Meta de 30 aceitas por rota e rodada (teto de 90 tentativas). Pontuação na descoberta (2019–2021), só membros.",
        "Custo: Structured estimado pelos tokens (US$ 2 / US$ 10 por milhão, entrada/saída; sem a leitura de cache);",
        "DSPy pelo custo informado pela API (litellm). A compilação MIPRO da rodada 2 caiu por falta de crédito e foi",
        "refeita: as chamadas da tentativa interrompida não foram registradas, então o custo real é um pouco maior.", "",
        cab, "|" + "---|" * len(tabela.columns), *corpo, "",
        f"**Total:** {tabela['tentativas'].sum()} tentativas, {tabela['aceitas'].sum()} aceitas, "
        f"{tabela['chamadas LLM'].sum()} chamadas, custo registrado ≈ US$ {num(tabela['custo US$'].sum())}.", "",
    ])
    (AQUI / "resultado.md").write_text(md, encoding="utf-8")
    return md


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--extrair-logs", type=Path, default=None)
    args = parser.parse_args()
    if args.extrair_logs:
        extrair_logs(args.extrair_logs)
    print(rodar())
