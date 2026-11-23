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


def _exportar_csvs(pasta_parquet, destino, mudar=lambda nome, df: df) -> str:
    """CSVs no layout do export da Economatica (latin1), a partir de um snapshot em parquet."""
    import pandas as pd

    destino.mkdir()
    for nome, arquivo in dados.ARQUIVOS_ECONOMATICA.items():
        mudar(nome, pd.read_parquet(pasta_parquet / f"{nome}.parquet")).to_csv(destino / arquivo, index=False, encoding="latin1")
    return str(destino)


def _volume_no_lugar_do_preco(nome, df):
    if nome == "preco_volume":
        df.iloc[:, [2, 4]] = df.iloc[:, [4, 2]].to_numpy()
    return df


@pytest.fixture
def raw_temporario(monkeypatch, tmp_path):
    monkeypatch.setattr(dados, "RAIZ", tmp_path)
    monkeypatch.setattr(dados, "DATA_RAW", tmp_path / "raw")
    return tmp_path / "raw"


def test_economatica_que_bate_entra_com_relatorio(raw_temporario, economatica_reduzida, universo_reduzido_csv, tmp_path):
    csvs = _exportar_csvs(economatica_reduzida, tmp_path / "export")
    novos = dados._economatica(csvs, HOJE, economatica_reduzida, universo_reduzido_csv)
    assert novos["economatica"] == "economatica_2026-12-05"
    relatorio = (raw_temporario / "economatica_2026-12-05" / "conferencia.md").read_text(encoding="utf-8")
    assert "reprovado" not in relatorio and "| preço | aprovado |" in relatorio


def test_economatica_que_nao_bate_e_recusada_sem_deixar_nada(raw_temporario, economatica_reduzida, universo_reduzido_csv, tmp_path):
    csvs = _exportar_csvs(economatica_reduzida, tmp_path / "export", _volume_no_lugar_do_preco)
    with pytest.raises(ErroConfiguracao, match="recusado") as erro:
        dados._economatica(csvs, HOJE, economatica_reduzida, universo_reduzido_csv)
    assert "preço" in str(erro.value) and "--aceitar-divergencias" in str(erro.value)
    assert not (raw_temporario / "economatica_2026-12-05").exists() and not (raw_temporario / "universo").exists()


def test_economatica_com_divergencia_aceita_fica_com_o_relatorio(raw_temporario, economatica_reduzida, universo_reduzido_csv,
                                                                 tmp_path, capsys):
    csvs = _exportar_csvs(economatica_reduzida, tmp_path / "export", _volume_no_lugar_do_preco)
    dados._economatica(csvs, HOJE, economatica_reduzida, universo_reduzido_csv, aceitar_divergencias=True)
    assert "| preço | reprovado |" in (raw_temporario / "economatica_2026-12-05" / "conferencia.md").read_text(encoding="utf-8")
    assert (raw_temporario / "universo" / "universo_2026-12-05.csv").exists()
    assert "divergências" in capsys.readouterr().out


def test_snapshot_base_ilegivel_nao_deixa_pasta_pela_metade(raw_temporario, economatica_reduzida, universo_reduzido_csv, tmp_path):
    csvs = _exportar_csvs(economatica_reduzida, tmp_path / "export")
    base_vazia = tmp_path / "base_vazia"
    base_vazia.mkdir()
    with pytest.raises(Exception):
        dados._economatica(csvs, HOJE, base_vazia, universo_reduzido_csv)
    assert not (raw_temporario / "economatica_2026-12-05").exists()


def test_cli_tem_a_opcao_de_aceitar_divergencias():
    from adda import __main__ as cli

    args = cli.montar_parser().parse_args(["update-data", "--fontes", "economatica", "--economatica-csv", "x",
                                           "--aceitar-divergencias"])
    assert args.aceitar_divergencias is True


def test_economatica_exige_pasta(fontes_falsas):
    with pytest.raises(ErroConfiguracao, match="--economatica-csv"):
        dados.atualizar(["economatica"], hoje=HOJE)


def test_economatica_pasta_incompleta(fontes_falsas, tmp_path):
    (tmp_path / "preco_volume.csv").write_text("x")
    with pytest.raises(ErroConfiguracao, match="não encontrados"):
        dados.atualizar(["economatica"], economatica_csv=str(tmp_path), hoje=HOJE)
