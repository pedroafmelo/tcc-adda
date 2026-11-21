"""Testes de data_extraction/ruido_trends.py."""

from __future__ import annotations

import pandas as pd

from data_extraction import ruido_trends


class ProviderFalso:
    def coletar_lote(self, termos):
        datas = pd.date_range("2020-01-01", periods=4, freq="MS", name="date")
        return pd.DataFrame({termos[0]: [10.0, 20.0, 30.0, 42.0]}, index=datas)


def test_medir_ruido_compara_com_cache_sem_tocar_nele(tmp_path):
    cache = tmp_path / "Petrobras.parquet"
    pd.DataFrame(
        {
            "termo": "Petrobras",
            "categoria": "empresa",
            "ticker_ativo": "PETR3",
            "data": pd.date_range("2020-01-01", periods=4, freq="MS"),
            "valor": [10.0, 20.0, 30.0, 40.0],
        }
    ).to_parquet(cache)
    antes = cache.read_bytes()

    resultado = ruido_trends.medir_ruido(["Petrobras"], ProviderFalso(), caminho_cache=lambda termo: cache)

    assert cache.read_bytes() == antes
    linha = resultado.set_index("termo").loc["Petrobras"]
    assert linha["n_meses"] == 4
    assert linha["dif_media_abs"] == 0.5  # só o último mês difere, em 2 pontos
    assert linha["correlacao"] > 0.99
