"""Early stopping das redes finalistas na seleção oficial da v6 (2026-11-26).

GRU da Structured (h = 16) e GRU da DSPy (h = 8), lr 0,003, lote 64, na repontuação da seleção
(ensemble de 10 sementes, walk-forward com teste em 2016–2021). A época escolhida (E*) de cada
semente e bloco vem do registro gravado pela própria seleção
(`modelagem/resultados/epocas_early_stopping_v6.jsonl`); nada é treinado de novo aqui. As
contagens de sequências são refeitas com o mesmo código da seleção (sequências de 12 meses, mesmas
máscaras), e o total de treino é conferido contra o registro.

Regra (`modelagem.recorrentes.treinar_com_parada`): validação interna = os últimos 24 meses de
rótulo do treino; E* = época de menor MSE nela (até 100 épocas, paciência 5). Retreino no treino
inteiro por passos = E* × ⌈n_interno / lote⌉ passos do otimizador.

Saída: resultado.md (por bloco) e resultado.csv (por semente). Uso (da raiz):
uv run python -m analises.early_stopping.rodar"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from adda import configuracao as cfgmod
from mega_brain import consolidacao, painel, runner
from modelagem import dados, particao, sequencias, tuning
from modelagem.orquestracao import LOOKBACK
from modelagem.selecao import EPOCAS_V6

AQUI = Path(__file__).resolve().parent
CONFIG_V6 = AQUI.parent.parent / "alocacao" / "resultados" / "versoes" / "v6_rede_calibrada" / "configuracao_final.json"
FINALISTAS = {"structured": "Structured", "dspy": "DSPy"}


def contagens(registros, panel, alvo, meses_validacao: int) -> pd.DataFrame:
    """n de sequências de treino, de treino interno e de validação interna por ano de teste."""
    X = dados.montar_matriz_features(registros, panel)
    janelas = particao.gerar_janelas_walk_forward(X.index.get_level_values("data"), *tuning.JANELA_TUNING, treino_minimo_anos=2)
    _, _, indice = sequencias.construir_sequencias(X, alvo, LOOKBACK)
    datas = indice.get_level_values("data")
    linhas = []
    for janela in janelas:
        mask_treino, mask_teste = particao.mascaras_treino_teste(datas, janela)
        datas_treino = pd.DatetimeIndex(datas[mask_treino])
        inicio_validacao = datas_treino.max() - pd.DateOffset(months=meses_validacao - 1)
        n_interno = int((datas_treino < inicio_validacao).sum())
        linhas.append({"ano_teste": datas_treino.max().year + 1, "n_treino": int(mask_treino.sum()), "n_interno": n_interno,
                       "n_validacao": int(mask_treino.sum()) - n_interno, "rotulo_de": datas_treino.min(),
                       "rotulo_ate": datas_treino.max(), "inicio_validacao": inicio_validacao})
    return pd.DataFrame(linhas)


def _faixa(s: pd.Series) -> str:
    mediana = f"{s.median():g}".replace(".", ",")  # mediana de 10 sementes pode cair em ,5
    return f"{mediana} ({int(s.min())}–{int(s.max())})" if s.min() != s.max() else f"{int(s.min())}"


def rodar() -> pd.DataFrame:
    cfgmod.aplicar(cfgmod.carregar())  # dados da v6
    cfg = json.loads(CONFIG_V6.read_text(encoding="utf-8"))
    parada = cfg["protocolo"]["early_stopping"]
    epocas = pd.DataFrame([json.loads(l) for l in EPOCAS_V6.read_text(encoding="utf-8").splitlines()])
    panel = painel.construir_painel()
    alvo = runner.calcular_alvo(panel)
    configs = consolidacao.montar_configuracoes(CONFIG_V6)

    tabelas = []
    md = ["# Early stopping das redes finalistas na seleção da v6", "",
          f"Repontuação da seleção (10 sementes), teste em 2016–2021; até {parada['epocas_max']} épocas, paciência "
          f"{parada['paciencia']}, validação interna = últimos {parada['meses_validacao']} meses de rótulo do treino.",
          "Observações = sequências de 12 meses (ativo-mês com alvo). E* e passos: mediana (mín.–máx.) das 10 sementes.",
          "Passos = E* × ⌈n interno / lote⌉, todos dados no retreino com o treino inteiro.", ""]
    for config, nome in FINALISTAS.items():
        modelo = cfg["modelos"][config]
        assert modelo["modelo"] == "gru", config
        p = modelo["params"]
        lote = p["tamanho_lote"]
        r = epocas[(epocas.config == config) & (epocas.modelo == "gru") & (epocas.etapa == "repontuacao")
                   & (epocas.hidden_size == p["hidden_size"]) & (epocas.taxa_aprendizado == p["taxa_aprendizado"])
                   & (epocas.tamanho_lote == lote)]
        assert len(r) == 60 and not r.duplicated(["semente", "ano_teste"]).any(), f"{config}: esperava 10 sementes x 6 blocos"
        n = contagens(configs[config], panel, alvo, parada["meses_validacao"])
        t = r.merge(n, on="ano_teste", suffixes=("_registro", ""))
        assert (t.n_treino_registro == t.n_treino).all(), f"{config}: contagem de treino não bate com o registro da seleção"
        t["lotes_por_epoca_interno"] = np.ceil(t.n_interno / lote).astype(int)
        t["passos"] = t.epoca_otima * t.lotes_por_epoca_interno
        # conferência da regra: o retreino dá exatamente `passos` (épocas = ⌈passos / lotes por época no treino inteiro⌉)
        t["epocas_retreino"] = [math.ceil(s / math.ceil(nt / lote)) for s, nt in zip(t.passos, t.n_treino)]
        tabelas.append(t)

        md += [f"## {nome} (GRU, h = {p['hidden_size']}, lr {str(p['taxa_aprendizado']).replace('.', ',')}, lote {lote})", "",
               "| Bloco (ano de teste) | Obs. de treino | Treino interno | Validação interna | Lote | E* | Passos no retreino |",
               "|---|---|---|---|---|---|---|"]
        for ano, g in t.groupby("ano_teste"):
            l = g.iloc[0]
            mil = lambda x: f"{x:,}".replace(",", ".")
            md.append(f"| {ano} | {mil(l.n_treino)} | {mil(l.n_interno)} | {mil(l.n_validacao)} | {lote} | "
                      f"{_faixa(g.epoca_otima)} | {_faixa(g.passos)} |")
        md += ["", f"E* em todas as 60 combinações: mediana {t.epoca_otima.median():g}, "
               f"de {int(t.epoca_otima.min())} a {int(t.epoca_otima.max())}; "
               f"{int((t.epoca_otima <= 5).sum())} de 60 com E* <= 5.", ""]
    resultado = pd.concat(tabelas, ignore_index=True)
    resultado.to_csv(AQUI / "resultado.csv", index=False)
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return resultado


if __name__ == "__main__":
    rodar()
    print((AQUI / "resultado.md").read_text())
