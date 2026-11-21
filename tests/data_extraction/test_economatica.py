"""Testes de data_extraction/economatica.py (conversão única dos exports da
Economática de CSV para parquet, preservando o texto bruto)."""

from __future__ import annotations

import pandas as pd

from data_extraction import economatica


def test_converter_snapshots_preserva_texto_bruto(tmp_path):
    origem = tmp_path / "preco_volume.csv"
    origem.write_bytes("Ativo,Data,Preço\nPETR4<XBSP>,Jan-2008,\"1,5\"\nVALE3<XBSP>,Fev-2008,-\n".encode("latin1"))

    [destino] = economatica.converter_snapshots({"preco_volume": origem}, tmp_path / "economatica")

    relido = pd.read_parquet(destino)
    assert destino.name == "preco_volume.parquet"
    assert list(relido.columns) == ["Ativo", "Data", "Preço"]
    assert relido["Data"].tolist() == ["Jan-2008", "Fev-2008"]
    assert relido["Preço"].tolist() == ["1,5", "-"]
