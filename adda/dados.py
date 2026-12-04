"""`adda update-data`: baixa dados novos como snapshots NOVOS (arquivos datados).
Nada do que o YAML oficial aponta é sobrescrito; para usar os dados novos, copie o
YAML, aponte o bloco `dados` para os arquivos que o comando imprime, estenda
`treino.janela_avaliacao` se quiser e rode `adda train`.

Fontes:
- macro: BCB (SGS/PTAX) e IBGE (SIDRA) -- automático, sem chave;
- vix: yfinance -- automático, sem chave;
- trends: Google Trends via SerpApi (SERPAPI_KEY e TRENDS_PROVIDER=serpapi no .env)
  ou pytrends (grátis, sujeito a bloqueio); cada coleta renormaliza a série inteira;
- fatores: fatores próprios, endpoint público do Fatores Brasil (sem chave);
- economatica: preço, volume, composição do Ibovespa e fundamentos -- sem fonte
  gratuita equivalente. Exporte os CSVs (mesmo layout dos usados no TCC) e passe a
  pasta em --economatica-csv; o export é conferido contra o snapshot em uso
  (adda/conferencia.py) e recusado se não bater; o universo de ativos é regerado a
  partir dele. O Datafeed (URLs com token próprio) ainda não está integrado."""

from __future__ import annotations

import importlib
import shutil
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from adda.configuracao import DATA_RAW, RAIZ, ErroConfiguracao

ARQUIVOS_ECONOMATICA = {  # nome do parquet -> nome do CSV exportado (layout dos exports do TCC)
    "preco_volume": "preco_volume.csv",
    "ibovespa": "ibovespa.csv",
    "fundamentos": "fundamentos.csv",
    "composicao_ibov": "composicao_ibov.csv",
    "acoes_completo": "acoes_completo.csv",
}


def _relativo(caminho: Path) -> str:
    return str(Path(caminho).resolve().relative_to(RAIZ))


def _trends(hoje: date) -> Path:
    from data_extraction import config

    # a coleta vai até o mês corrente (o TCC congelou em 2026-07-01); o default do cache é lido no import
    config.TIMEFRAME = f"{config.DATA_INICIO} {hoje:%Y-%m-01}"
    from data_extraction import trends

    trends = importlib.reload(trends)
    return trends.extrair(hoje)


def _economatica(pasta_csv: str | None, hoje: date, base: Path, universo_base: Path,
                 aceitar_divergencias: bool = False) -> dict[str, str]:
    """Converte o export e confere contra o snapshot em uso (`base`, com o universo dele);
    se não bater, recusa e apaga o que criou, a menos de `aceitar_divergencias`."""
    from adda import conferencia
    from data_extraction import build_universo, economatica
    from data_extraction import config as data_config

    if not pasta_csv:
        raise ErroConfiguracao("--fontes economatica exige --economatica-csv <pasta com os CSVs exportados>")
    origem = {nome: Path(pasta_csv) / arquivo for nome, arquivo in ARQUIVOS_ECONOMATICA.items()}
    faltando = [str(c) for c in origem.values() if not c.exists()]
    if faltando:
        raise ErroConfiguracao(f"CSVs da Economatica não encontrados: {', '.join(faltando)}")
    destino = DATA_RAW / f"economatica_{hoje:%Y-%m-%d}"
    if destino.exists():
        raise ErroConfiguracao(f"{_relativo(destino)} já existe (já atualizado hoje?)")
    economatica.converter_snapshots(origem, destino)

    try:
        testes = conferencia.conferir(base, destino, data_config.carregar_universo(universo_base))
    except Exception:
        shutil.rmtree(destino)  # sem conferência, o snapshot novo não fica
        raise
    titulo = f"Conferência do export da Economatica ({destino.name} contra {base.name})"
    (destino / "conferencia.md").write_text(conferencia.relatorio(testes, titulo), encoding="utf-8")
    if not all(t.aprovado for t in testes):
        if not aceitar_divergencias:
            shutil.rmtree(destino)  # recusado: não deixa snapshot pela metade
            raise ErroConfiguracao(
                f"export da Economatica recusado: não bate com o snapshot em uso ({base.name}) no período em comum.\n"
                f"{conferencia.resumo(testes)}\n"
                "Confira o layout do export (mesmas colunas, na mesma ordem, preço ajustado por proventos). Se a "
                "diferença for legítima (dado revisado pela Economatica), rode de novo com --aceitar-divergencias.")
        print(f"aviso: export importado com divergências (--aceitar-divergencias); detalhes em "
              f"{_relativo(destino / 'conferencia.md')}\n{conferencia.resumo(testes)}")
    else:
        print(f"conferência do export: {len(testes)} testes aprovados ({_relativo(destino / 'conferencia.md')})")
    universo = DATA_RAW / "universo" / f"universo_{hoje:%Y-%m-%d}.csv"
    universo.parent.mkdir(parents=True, exist_ok=True)
    build_universo.gerar_universo(destino / "composicao_ibov.parquet", destino / "acoes_completo.parquet", universo)
    return {"economatica": destino.name, "universo": _relativo(universo)}


def atualizar(fontes: list[str], economatica_csv: str | None = None, hoje: date | None = None, cfg=None,
              aceitar_divergencias: bool = False) -> dict[str, str]:
    """Roda as fontes pedidas e devolve {campo do bloco `dados`: snapshot novo}. O export da
    Economatica é conferido contra o snapshot do `cfg` (padrão: o oficial)."""
    from data_extraction import fatores, macro, vix

    load_dotenv()
    hoje = hoje or date.today()
    novos: dict[str, str] = {}
    erros: list[str] = []
    # Economatica primeiro: o universo novo (membros novos do índice) define os termos do Trends
    for fonte in sorted(fontes, key=lambda f: f != "economatica"):
        try:
            if fonte == "macro":
                macro.extrair(hoje)
                novos["macro"] = f"{hoje:%Y-%m-%d}"
            elif fonte == "vix":
                novos["vix"] = Path(vix.extrair(hoje)).name
            elif fonte == "trends":
                novos["trends"] = Path(_trends(hoje)).name
            elif fonte == "fatores":
                novos["fatores"] = Path(fatores.extrair(hoje)).name
            elif fonte == "economatica":
                from adda import configuracao
                from data_extraction import config as data_config

                caminhos = configuracao.caminhos_dados((cfg or configuracao.carregar()).dados)
                novos |= _economatica(economatica_csv, hoje, caminhos["economatica"], caminhos["universo"],
                                      aceitar_divergencias)
                data_config.UNIVERSO_CSV = RAIZ / novos["universo"]
        except ErroConfiguracao:
            raise
        except Exception as erro:  # uma fonte fora do ar não impede as outras
            erros.append(f"{fonte}: {erro}")
    if novos:
        print("\nSnapshots novos -- para usá-los, copie config/v7.yaml, mude `nome` e ponha no bloco `dados`:")
        for campo, valor in novos.items():
            print(f"  {campo}: {valor}")
    for erro in erros:
        print(f"falhou {erro}")
    if erros and not novos:
        raise ErroConfiguracao("nenhuma fonte foi atualizada")
    return novos
