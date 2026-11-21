"""Estilo das figuras do artigo do TCC (documento em LaTeX).

Casa com as figuras já feitas em TikZ/pgfplots: fonte Computer Modern (CMU
Serif, que tem acentos -- a cmr10 do matplotlib não tem), nenhum título dentro
da imagem (título e fonte ficam na legenda "Figura N" do LaTeX), legenda em
caixa abaixo do gráfico, eixos pretos e grade discreta. Salva PDF vetorial
(para o \\includegraphics) e PNG (pré-visualização).

Uso: `aplicar_estilo()` antes de criar a figura; `salvar(fig, caminho_sem_extensao)`."""

from __future__ import annotations

import locale
from pathlib import Path

import matplotlib
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap

# Ordem categórica fixa (validada: separação para daltonismo e contraste).
SERIES = ["#2a78d6", "#eb6834"]  # 1: azul, 2: laranja
TEXTO = "#0b0b0b"
TEXTO_SECUNDARIO = "#52514e"
GRADE = "#e4e3df"
# Divergente: azul (negativo) <-> cinza neutro <-> vermelho (positivo).
DIVERGENTE = LinearSegmentedColormap.from_list("tcc_divergente", ["#2a78d6", "#f0efec", "#e34948"])

LARGURA_TEXTO = 6.3  # polegadas -- \textwidth de um artigo A4 com margens padrão


def aplicar_estilo() -> None:
    try:  # vírgula decimal nos eixos, como no texto em português
        locale.setlocale(locale.LC_NUMERIC, "pt_BR.UTF-8")
    except locale.Error:
        pass
    for arquivo in (Path.home() / "Library" / "Fonts").glob("cmun*.otf"):
        font_manager.fontManager.addfont(str(arquivo))
    matplotlib.rcParams.update({
        "font.family": "serif",
        "font.serif": ["CMU Serif", "DejaVu Serif"],
        "mathtext.fontset": "cm",
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "text.color": TEXTO,
        "axes.labelcolor": TEXTO,
        "axes.edgecolor": TEXTO,
        "axes.linewidth": 0.8,
        "xtick.color": TEXTO,
        "ytick.color": TEXTO,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "axes.grid": True,
        "grid.color": GRADE,
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "legend.frameon": True,
        "legend.edgecolor": TEXTO,
        "legend.fancybox": False,
        "lines.linewidth": 1.4,
        "savefig.bbox": "tight",
        "axes.formatter.use_locale": True,
        "pdf.fonttype": 42,  # fonte embutida como TrueType (texto selecionável no PDF)
    })


def numero(valor: float, casas: int = 2) -> str:
    """Número para rótulo dentro do gráfico: vírgula decimal e sinal de menos tipográfico."""
    return f"{valor:.{casas}f}".replace(".", ",").replace("-", "\u2212")


def salvar(fig, caminho_sem_extensao: Path) -> None:
    caminho_sem_extensao = Path(caminho_sem_extensao)
    caminho_sem_extensao.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(caminho_sem_extensao.with_suffix(".pdf"))
    fig.savefig(caminho_sem_extensao.with_suffix(".png"), dpi=300)
