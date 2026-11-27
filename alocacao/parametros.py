"""Parâmetros da alocação (Black-Litterman + Markowitz) num só lugar.

Os defaults são exatamente os valores da configuração oficial (v6); quem não
passa parâmetros (ablações, testes antigos) continua com o mesmo cálculo. O YAML
de configuração (`config/v6.yaml`, via `adda.configuracao`) monta uma instância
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
