"""Conferência de um export novo da Economatica contra o snapshot em uso, antes de o
`update-data` aceitá-lo. O painel lê as colunas pela posição: um export com colunas
trocadas, preço sem ajuste por proventos ou volume em outra unidade entraria calado.

Compara, no período em comum (sem o último mês do snapshot antigo, que pode ter sido
exportado no meio do mês): cabeçalho, cobertura, retorno mensal (não o nível -- provento
novo reajusta o histórico por uma constante), volume, Ibovespa, composição e fundamentos.
Spec: docs/superpowers/specs/2026-11-23-conferencia-economatica-design.md"""

from __future__ import annotations

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ARQUIVOS = ("preco_volume", "ibovespa", "composicao_ibov", "fundamentos", "acoes_completo")
TOL_RETORNO = 0.001  # 0,1 p.p.
TOL_VOLUME = 0.01  # 1%
TOL_IBOV = 0.0001  # 0,01 p.p.
TOL_PESO = 0.01  # pesos do índice vêm em %: 0,01 p.p.
TOL_FUNDAMENTOS = 0.01  # 1%
MINIMO = 0.99
MINIMO_FUNDAMENTOS = 0.95  # empresas reapresentam balanços
N_EXEMPLOS = 5


@dataclass
class Teste:
    nome: str
    aprovado: bool
    detalhe: str
    exemplos: list[str] = field(default_factory=list)


def _pct(valor: float, casas: int = 1) -> str:
    return f"{100 * valor:.{casas}f}%".replace(".", ",")


def _ret(valor: float) -> str:
    return f"{100 * valor:+.2f}%".replace(".", ",")


def _mes(data) -> str:
    return "—" if data is None or pd.isna(data) else f"{pd.Timestamp(data):%m/%Y}"


def _ascii(coluna) -> str:
    # o export de hoje já vem com acento corrompido ("exercÃ­cio"): compara só letras e números ASCII
    return re.sub(r"[^a-z0-9]", "", str(coluna).lower().encode("ascii", "ignore").decode())


def _cabecalho(antiga: Path, nova: Path) -> Teste:
    erros = []
    for nome in ARQUIVOS:
        esperado, veio = (pq.read_schema(p / f"{nome}.parquet").names for p in (antiga, nova))
        if [_ascii(c) for c in esperado] != [_ascii(c) for c in veio]:
            erros.append(f"{nome}: esperado {esperado}, veio {veio}")
    detalhe = "mesmas colunas, na mesma ordem" if not erros else f"{len(erros)} arquivo(s) com colunas diferentes ou fora de ordem"
    return Teste("cabeçalho", not erros, detalhe, erros)


@contextmanager
def _pasta(pasta: Path):
    """Os carregadores do painel leem de `painel.PASTA_ECONOMATICA`."""
    from mega_brain import painel

    antes = painel.PASTA_ECONOMATICA
    painel.PASTA_ECONOMATICA = pasta
    try:
        yield painel
    finally:
        painel.PASTA_ECONOMATICA = antes


def _ler(pasta: Path, universo: list) -> dict:
    """Mesma leitura do painel (só os ativos do universo do snapshot em uso)."""
    with _pasta(pasta) as painel:
        return {"pv": painel.carregar_preco_volume(universo), "ibov": painel.carregar_ibovespa(),
                "comp": painel.carregar_composicao_ibov(universo), "fund": painel.carregar_fundamentos(universo)}


def _antes_do_ultimo(serie: pd.Series) -> tuple[pd.Series, pd.Timestamp]:
    datas = serie.index.get_level_values("data")
    ultimo = datas.max()
    return serie[datas < ultimo], ultimo


def _cobertura(antigo: dict, novo: dict) -> Teste:
    precos, ultimo = _antes_do_ultimo(antigo["pv"]["preco"].dropna())
    novos = novo["pv"]["preco"].dropna()
    ultimo_novo = novos.index.get_level_values("data").max() if len(novos) else None
    presentes = precos.index.isin(novos.index)
    fracao = float(presentes.mean()) if len(precos) else 0.0
    faltam = pd.Series(1, index=precos.index[~presentes]).groupby(level="ativo").size().sort_values(ascending=False)
    exemplos = [f"{ativo}: {n} mês(es) com preço no snapshot atual e sem preço no export" for ativo, n in faltam.head(N_EXEMPLOS).items()]
    chega = ultimo_novo is not None and ultimo_novo >= ultimo
    if not chega:
        exemplos.insert(0, f"o export termina em {_mes(ultimo_novo)}, antes do snapshot atual ({_mes(ultimo)})")
    detalhe = (f"{_pct(fracao)} dos pares ativo-mês com preço no snapshot atual estão no export (mínimo {_pct(MINIMO, 0)}); "
               f"export vai até {_mes(ultimo_novo)} (atual: {_mes(ultimo)})")
    return Teste("cobertura", fracao >= MINIMO and chega, detalhe, exemplos)


def _comparar(nome: str, antes: pd.Series, depois: pd.Series, tolerancia: float, minimo: float, descricao: str,
              relativo: bool = False, formato=_ret) -> Teste:
    """Fração dos pares em comum que batem dentro da tolerância; exemplos = maiores diferenças."""
    comum = antes.dropna().index.intersection(depois.dropna().index)
    if len(comum) == 0:
        return Teste(nome, False, f"nenhum valor em comum com o snapshot atual ({descricao})")
    a, b = antes[comum], depois[comum]
    diferenca = (b / a - 1).abs() if relativo else (b - a).abs()
    diferenca = diferenca.fillna(np.inf)  # divisão por zero conta como divergência
    fracao = float((diferenca <= tolerancia).mean())
    piores = diferenca.sort_values(ascending=False).head(N_EXEMPLOS)
    piores = piores[piores > tolerancia]
    exemplos = [f"{_rotulo(chave)}: antes {formato(a[chave])}, agora {formato(b[chave])}" for chave in piores.index]
    return Teste(nome, fracao >= minimo, f"{_pct(fracao)} de {len(comum)} {descricao} batem (mínimo {_pct(minimo, 0)})", exemplos)


def _rotulo(chave) -> str:
    if isinstance(chave, tuple):
        return f"{chave[0]} {_mes(chave[1])}"
    return _mes(chave)


def _preco_e_volume(antigo: dict, novo: dict) -> list[Teste]:
    def retornos(precos: pd.Series) -> pd.Series:
        return precos.groupby(level="ativo").pct_change(fill_method=None)

    precos_antigos, ultimo = _antes_do_ultimo(antigo["pv"]["preco"])
    ret_antes = retornos(antigo["pv"]["preco"])[precos_antigos.index]
    ret_depois = retornos(novo["pv"]["preco"])
    volume = antigo["pv"]["volume_financeiro"]
    volume = volume[(volume.index.get_level_values("data") < ultimo) & (volume > 0)]
    return [
        _comparar("preço", ret_antes, ret_depois, TOL_RETORNO, MINIMO, "retornos mensais (ativo-mês)"),
        _comparar("volume", volume, novo["pv"]["volume_financeiro"], TOL_VOLUME, MINIMO, "volumes mensais (ativo-mês)",
                  relativo=True, formato=lambda v: f"{v:,.0f}".replace(",", ".")),
    ]


def _ibovespa(antigo: dict, novo: dict) -> Teste:
    antes = antigo["ibov"].dropna()
    antes = antes.iloc[:-1]  # o último retorno usa o nível do último mês, que pode ser parcial
    teste = _comparar("ibovespa", antes, novo["ibov"], TOL_IBOV, 1.0, "retornos mensais do Ibovespa")
    faltam = antes.index.difference(novo["ibov"].dropna().index)
    if len(faltam):
        teste.aprovado = False
        teste.exemplos.insert(0, f"{len(faltam)} mês(es) sem Ibovespa no export (ex.: {_mes(faltam[0])})")
    return teste


def _composicao(antigo: dict, novo: dict) -> Teste:
    antes, ultimo = _antes_do_ultimo(antigo["comp"].dropna())
    depois = novo["comp"].dropna()
    depois = depois[depois.index.get_level_values("data") < ultimo]
    pares = antes.index.union(depois.index)
    a, b = antes.reindex(pares), depois.reindex(pares)
    # entrar ou sair do índice (peso de um lado só) conta como divergência
    return _comparar("composição", a.fillna(np.inf), b.fillna(np.inf), TOL_PESO, MINIMO,
                     "pesos no Ibovespa (ativo-mês)", formato=lambda v: "fora do índice" if np.isinf(v) else _pct(v / 100, 3))


def _fundamentos(antigo: dict, novo: dict) -> Teste:
    from mega_brain import painel

    chave = ["ativo", "disponivel_em"]
    indicadores = list(painel._COLUNAS_FUNDAMENTOS.values())
    a = antigo["fund"].drop_duplicates(chave, keep="last").set_index(chave)
    b = novo["fund"].drop_duplicates(chave, keep="last").set_index(chave)
    comum = a.index.intersection(b.index)
    cobertura = len(comum) / len(a) if len(a) else 0.0
    va, vb = a.loc[comum, indicadores], b.loc[comum, indicadores]
    perto = ((va - vb).abs() <= TOL_FUNDAMENTOS * np.maximum(va.abs(), vb.abs()) + 1e-9) | (va.isna() & vb.isna())
    linhas = perto.all(axis=1)
    fracao = float(linhas.mean()) if len(linhas) else 0.0
    exemplos = []
    for ativo, data in linhas[~linhas].index[:N_EXEMPLOS]:
        coluna = perto.loc[(ativo, data)].idxmin()
        exemplos.append(f"{ativo} balanço disponível em {data:%d/%m/%Y}, {coluna}: antes {va.loc[(ativo, data), coluna]}, "
                        f"agora {vb.loc[(ativo, data), coluna]}")
    if cobertura < MINIMO_FUNDAMENTOS:
        exemplos.insert(0, f"só {_pct(cobertura)} dos balanços do snapshot atual estão no export")
    detalhe = (f"{_pct(cobertura)} dos balanços presentes; {_pct(fracao)} deles com todos os indicadores a até "
               f"{_pct(TOL_FUNDAMENTOS, 0)} (mínimo {_pct(MINIMO_FUNDAMENTOS, 0)} nos dois)")
    return Teste("fundamentos", cobertura >= MINIMO_FUNDAMENTOS and fracao >= MINIMO_FUNDAMENTOS, detalhe, exemplos)


def conferir(pasta_antiga: Path, pasta_nova: Path, universo: list) -> list[Teste]:
    """Testes na ordem: cabeçalho, cobertura, preço, volume, ibovespa, composição, fundamentos."""
    testes = [_cabecalho(pasta_antiga, pasta_nova)]
    antigo = _ler(pasta_antiga, universo)
    try:
        novo = _ler(pasta_nova, universo)
    except Exception as erro:  # export ilegível: todos os testes de valor reprovam com o motivo
        motivo = f"não deu para ler o export como o painel lê: {type(erro).__name__}: {erro}"
        return testes + [Teste(nome, False, motivo) for nome in ("cobertura", "preço", "volume", "ibovespa", "composição", "fundamentos")]
    return testes + [_cobertura(antigo, novo), *_preco_e_volume(antigo, novo), _ibovespa(antigo, novo),
                     _composicao(antigo, novo), _fundamentos(antigo, novo)]


def relatorio(testes: list[Teste], titulo: str = "Conferência do export da Economatica") -> str:
    """Markdown com a tabela dos testes e os piores exemplos de cada reprovação."""
    linhas = [f"# {titulo}", "", "| Teste | Resultado | Detalhe |", "|---|---|---|"]
    linhas += [f"| {t.nome} | {'aprovado' if t.aprovado else 'reprovado'} | {t.detalhe} |" for t in testes]
    for t in testes:
        if t.exemplos:
            linhas += ["", f"## {t.nome}", *[f"- {exemplo}" for exemplo in t.exemplos]]
    return "\n".join(linhas) + "\n"


def resumo(testes: list[Teste]) -> str:
    """Uma linha por teste reprovado, com o primeiro exemplo (para a mensagem de erro)."""
    return "\n".join(f"  ✗ {t.nome}: {t.detalhe}" + (f" — ex.: {t.exemplos[0]}" if t.exemplos else "")
                     for t in testes if not t.aprovado)
