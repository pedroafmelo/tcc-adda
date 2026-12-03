"""Parâmetros da alocação (Black-Litterman + Markowitz) num só lugar.

Os defaults são exatamente os valores da configuração v6 (volatilidade total nas
views); a oficial v7 só muda `volatilidade_views` para "residual". Quem reproduz a
oficial passa os parâmetros do YAML (`config/v7.yaml`, via `adda.configuracao`), que monta uma instância
com os valores do usuário -- as travas de valores absurdos ficam lá."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParametrosAlocacao:
    tau: float = 0.05  # incerteza do prior: Ω = τ·Σ_ii e (τΣ)⁻¹ no posterior
    g_regime: float = 2.0  # multiplica δ e Ω no regime de estresse
    teto_por_ativo: float = 0.10
    custo_por_perna: float = 0.0020  # 20 bps em cada perna (compra ou venda)
    volume_minimo: float = 50_000  # volume financeiro do mês anterior (filtro de liquidez)
    delta_contingencia: float = 2.5  # δ usado quando o δ implícito sai <= 0
    historico_minimo_meses: int = 24
    # onde o g atua (oficial: nos dois); desligar um só serve à decomposição do efeito do regime
    regime_no_omega: bool = True
    regime_no_delta: bool = True
    # σ das views de Grinold-Kahn: "total" (raiz da diagonal de Σ, oficial) ou "residual" (contra o Ibovespa, como no livro)
    volatilidade_views: str = "total"
