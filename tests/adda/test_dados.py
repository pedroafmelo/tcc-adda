"""`adda update-data` com as fontes simuladas (sem rede): imprime os snapshots
novos, uma fonte com erro não derruba as outras, Economatica exige a pasta."""

from __future__ import annotations

from datetime import date

import pytest

from adda import dados
from adda.configuracao import ErroConfiguracao

HOJE = date(2026, 12, 5)


@pytest.fixture
def fontes_falsas(monkeypatch, tmp_path):
    from data_extraction import fatores, macro, vix

    monkeypatch.setattr(macro, "extrair", lambda d: [tmp_path / "cdi.parquet"])
    monkeypatch.setattr(vix, "extrair", lambda d: tmp_path / f"vix_{d:%Y-%m-%d}.parquet")
    monkeypatch.setattr(dados, "_trends", lambda d: tmp_path / f"trends_{d:%Y-%m-%d}.parquet")

    def fora_do_ar(d):
        raise RuntimeError("endpoint dos fatores fora do ar")

    monkeypatch.setattr(fatores, "extrair", fora_do_ar)


def test_snapshots_novos_e_falha_isolada(fontes_falsas, capsys):
    novos = dados.atualizar(["macro", "vix", "trends", "fatores"], hoje=HOJE)
    assert novos == {"macro": "2026-12-05", "vix": "vix_2026-12-05.parquet", "trends": "trends_2026-12-05.parquet"}
    saida = capsys.readouterr().out
    assert "falhou fatores" in saida and "trends: trends_2026-12-05.parquet" in saida


def test_economatica_exige_pasta(fontes_falsas):
    with pytest.raises(ErroConfiguracao, match="--economatica-csv"):
        dados.atualizar(["economatica"], hoje=HOJE)


def test_economatica_pasta_incompleta(fontes_falsas, tmp_path):
    (tmp_path / "preco_volume.csv").write_text("x")
    with pytest.raises(ErroConfiguracao, match="não encontrados"):
        dados.atualizar(["economatica"], economatica_csv=str(tmp_path), hoje=HOJE)
