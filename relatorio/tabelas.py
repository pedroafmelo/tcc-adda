"""Tabelas do backtest em Markdown (leitura) e LaTeX (para `\\input{}` no artigo)."""

from __future__ import annotations

from pathlib import Path


def num(valor, casas: int = 2, sinal: bool = True) -> str:
    if valor is None:
        return "—"
    return f"{valor:{'+' if sinal else ''}.{casas}f}".replace(".", ",")


def pct(valor) -> str:
    return "—" if valor is None else num(100 * valor, 1) + "%"


def linha_carteira(nome: str, m: dict, holdout: dict | None) -> list[str]:
    return [
        nome, pct(m["acumulado_bruto"]), pct(m["acumulado_liquido"]),
        num(m["sharpe_liquido"]) if m["sharpe_liquido"] is not None else "—", pct(m["max_drawdown"]),
        num(m["turnover_medio"], sinal=False) if m["turnover_medio"] is not None else "—",
        pct(holdout["acumulado_bruto"]) if holdout else "—",
    ]


def _tex(texto: str) -> str:
    for de, para in (("\\", r"\textbackslash{}"), ("%", r"\%"), ("_", r"\_"), ("&", r"\&"), ("#", r"\#")):
        texto = texto.replace(de, para)
    return texto


def escrever(nome: str, cabecalho: list[str], linhas: list[list[str]], pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    md = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    md += ["| " + " | ".join(linha) + " |" for linha in linhas]
    (pasta / f"{nome}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    tex = [r"\begin{tabular}{l" + "r" * (len(cabecalho) - 1) + "}", r"\hline",
           " & ".join(_tex(c) for c in cabecalho) + r" \\", r"\hline"]
    tex += [" & ".join(_tex(c) for c in linha) + r" \\" for linha in linhas]
    tex += [r"\hline", r"\end{tabular}"]
    (pasta / f"{nome}.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
