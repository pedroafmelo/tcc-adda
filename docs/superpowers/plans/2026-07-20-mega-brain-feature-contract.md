# Contrato de Interface da Feature (mega_brain) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar `mega_brain/contract.py`, o módulo compartilhado que define o contrato de
interface de toda feature candidata da Etapa 2 (ADFS): assinatura fixa da função,
normalização cross-sectional aplicada pelo harness, validação de formato de saída, e a
estrutura de metadata de uma candidata.

**Architecture:** Um único módulo novo (`mega_brain/contract.py`) com três peças
independentes entre si — uma dataclass de metadata e duas funções puras (`normalizar_cross_sectional`,
`validar_formato_saida`) que operam sobre `pd.Series`/`pd.DataFrame`. Nenhuma dependência
de I/O, rede ou dado real — tudo testável com painel sintético em memória.

**Tech Stack:** Python ≥3.12, pandas 3.0.3, pytest, uv.

## Global Constraints

- Painel de entrada: `pd.DataFrame` em long format, `MultiIndex` com níveis nomeados
  exatamente `ativo` e `data`.
- Toda candidata expõe uma função com nome fixo: `compute_feature(panel: pd.DataFrame) -> pd.Series`.
  Este plano **não** implementa `compute_feature` em si (isso é código gerado por LLM,
  fora deste módulo) — só a infraestrutura que valida e processa seu retorno.
- `compute_feature` retorna o sinal **bruto** (não normalizado); o harness normaliza
  depois, sempre, via `normalizar_cross_sectional`.
- O índice do retorno de `compute_feature` deve bater **exatamente** com `panel.index`
  (mesmo `MultiIndex`, sem faltar nem sobrar linha); `NaN` é permitido onde não for
  possível calcular, mas a linha não pode estar ausente.
- Ordem de execução obrigatória: `validar_formato_saida` roda **antes** de
  `normalizar_cross_sectional` — nunca normalizar um retorno ainda não validado.
- Justificativa econômica é um campo separado (`CandidateMetadata.justificativa`), nunca
  dentro do código executado.
- Datas em que o desvio padrão cross-sectional é zero (todos os ativos com o mesmo valor
  bruto) devem gerar `NaN` naquela data em `normalizar_cross_sectional`, nunca `inf`.
- Testes não dependem de dado real da Economática (que ainda não existe no repo) — usam
  painel sintético.

---

## Task 1: Scaffolding do pacote `mega_brain` + `CandidateMetadata`

**Files:**
- Create: `mega_brain/__init__.py`
- Create: `mega_brain/contract.py`
- Create: `tests/mega_brain/__init__.py`
- Create: `tests/mega_brain/test_contract.py`

**Interfaces:**
- Produces: `CandidateMetadata` — `dataclass(frozen=True)` com campos `code: str`,
  `justificativa: str`, `rota: Literal["structured", "dspy"]`. Usado pelas rotas de
  geração (passos futuros, fora deste plano) para empacotar uma candidata antes de
  salvar em `candidates/`.

- [ ] **Step 1: Write the failing test**

Criar `tests/mega_brain/__init__.py` vazio, com o mesmo padrão do resto do projeto:

```python
"""Testes do módulo mega_brain (síntese de features via LLM + RAG)."""
```

Criar `tests/mega_brain/test_contract.py` com o primeiro teste:

```python
"""Testes do contrato de interface da feature (mega_brain/contract.py)."""

from __future__ import annotations

import dataclasses

import pytest

from mega_brain import contract


def test_candidate_metadata_guarda_campos_e_e_imutavel():
    meta = contract.CandidateMetadata(
        code="def compute_feature(panel):\n    return panel['preco']",
        justificativa="Momentum de preço de curto prazo.",
        rota="structured",
    )
    assert meta.code.startswith("def compute_feature")
    assert meta.justificativa == "Momentum de preço de curto prazo."
    assert meta.rota == "structured"

    with pytest.raises(dataclasses.FrozenInstanceError):
        meta.rota = "dspy"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/mega_brain/test_contract.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'mega_brain'` (o pacote ainda
não existe).

- [ ] **Step 3: Write minimal implementation**

Criar `mega_brain/__init__.py`:

```python
"""Síntese de features via LLM + RAG + DSPy/MIPRO (Etapa 2 do ADFS)."""
```

Criar `mega_brain/contract.py`:

```python
"""Contrato de interface da feature: assinatura fixa que toda candidata gerada por
LLM deve seguir, normalização cross-sectional aplicada pelo harness (nunca pela
candidata) e validação de formato de saída."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class CandidateMetadata:
    """Metadata de uma candidata a feature, produzida por uma das rotas de geração.

    ``code`` é o único campo executado (via exec); ``justificativa`` nunca entra
    na execução — existe só para o metadata salvo em candidates/.
    """

    code: str
    justificativa: str
    rota: Literal["structured", "dspy"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/mega_brain/test_contract.py -v`
Expected: PASS (1 passed).

- [ ] **Step 5: Commit**

```bash
git add mega_brain/__init__.py mega_brain/contract.py tests/mega_brain/__init__.py tests/mega_brain/test_contract.py
git commit -m "feat(mega_brain): scaffolding do pacote + CandidateMetadata"
```

---

## Task 2: `normalizar_cross_sectional`

**Files:**
- Modify: `mega_brain/contract.py`
- Modify: `tests/mega_brain/test_contract.py`

**Interfaces:**
- Consumes: nada do Task 1 (peça independente no mesmo módulo).
- Produces: `normalizar_cross_sectional(raw: pd.Series) -> pd.Series` — recebe uma
  `Series` com `MultiIndex` níveis `ativo`/`data` e devolve outra `Series` com o mesmo
  índice, z-score calculado por data. Consumida pelo harness (passo futuro, fora deste
  plano) sempre depois de `validar_formato_saida` ter passado.

- [ ] **Step 1: Write the failing test**

Adicionar em `tests/mega_brain/test_contract.py` (após os imports existentes, ajustando o
bloco de imports no topo do arquivo):

```python
from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest

from mega_brain import contract


def _painel_sintetico() -> pd.DataFrame:
    ativos = ["PETR4", "VALE3", "ITUB4"]
    datas = pd.date_range("2020-01-31", periods=4, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    return pd.DataFrame(
        {
            "preco": np.arange(len(index), dtype=float),
            "trends_empresa": np.arange(len(index), dtype=float) * 2,
        },
        index=index,
    )


def test_candidate_metadata_guarda_campos_e_e_imutavel():
    meta = contract.CandidateMetadata(
        code="def compute_feature(panel):\n    return panel['preco']",
        justificativa="Momentum de preço de curto prazo.",
        rota="structured",
    )
    assert meta.code.startswith("def compute_feature")
    assert meta.justificativa == "Momentum de preço de curto prazo."
    assert meta.rota == "structured"

    with pytest.raises(dataclasses.FrozenInstanceError):
        meta.rota = "dspy"


def test_normalizar_cross_sectional_bate_com_zscore_manual():
    panel = _painel_sintetico()
    raw = panel["preco"]
    resultado = contract.normalizar_cross_sectional(raw)

    primeira_data = panel.index.get_level_values("data")[0]
    fatia_raw = raw.xs(primeira_data, level="data")
    esperado = (fatia_raw - fatia_raw.mean()) / fatia_raw.std()

    pd.testing.assert_series_equal(
        resultado.xs(primeira_data, level="data"), esperado, check_names=False
    )


def test_normalizar_cross_sectional_com_desvio_zero_gera_nan_sem_inf():
    ativos = ["PETR4", "VALE3", "ITUB4"]
    datas = pd.date_range("2020-01-31", periods=2, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    raw = pd.Series(5.0, index=index)  # mesmo valor bruto pra todo mundo, toda data

    resultado = contract.normalizar_cross_sectional(raw)

    assert resultado.isna().all()
    assert not np.isinf(resultado.dropna()).any()
```

Note que os dois testes novos (`test_normalizar_cross_sectional_*`) usam
`contract.normalizar_cross_sectional`, que ainda não existe.

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/mega_brain/test_contract.py -v`
Expected: `test_candidate_metadata_guarda_campos_e_e_imutavel` PASS; os dois testes de
`normalizar_cross_sectional` FAIL com `AttributeError: module 'mega_brain.contract' has
no attribute 'normalizar_cross_sectional'`.

- [ ] **Step 3: Write minimal implementation**

Em `mega_brain/contract.py`, adicionar o import de `pandas` no topo e a função ao final
do arquivo:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd


@dataclass(frozen=True)
class CandidateMetadata:
    """Metadata de uma candidata a feature, produzida por uma das rotas de geração.

    ``code`` é o único campo executado (via exec); ``justificativa`` nunca entra
    na execução — existe só para o metadata salvo em candidates/.
    """

    code: str
    justificativa: str
    rota: Literal["structured", "dspy"]


def normalizar_cross_sectional(raw: pd.Series) -> pd.Series:
    """Padroniza (z-score) o sinal bruto de uma feature, por data, cross-sectionalmente.

    Datas em que o desvio padrão entre ativos é zero (ou indefinido, com menos de
    dois valores não-nulos) ficam com NaN nessa data inteira, em vez de gerar inf
    por divisão por zero.
    """

    def _zscore(grupo: pd.Series) -> pd.Series:
        desvio = grupo.std()
        if desvio == 0 or pd.isna(desvio):
            return pd.Series(float("nan"), index=grupo.index)
        return (grupo - grupo.mean()) / desvio

    return raw.groupby(level="data").transform(_zscore)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/mega_brain/test_contract.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add mega_brain/contract.py tests/mega_brain/test_contract.py
git commit -m "feat(mega_brain): normalizar_cross_sectional (z-score por data)"
```

---

## Task 3: `validar_formato_saida`

**Files:**
- Modify: `mega_brain/contract.py`
- Modify: `tests/mega_brain/test_contract.py`

**Interfaces:**
- Consumes: `_painel_sintetico()` (helper já criado no Task 2, mesmo arquivo de teste).
- Produces: `validar_formato_saida(resultado: Any, panel: pd.DataFrame) -> None` — lança
  `ValueError` com mensagem específica se `resultado` não for `pd.Series` ou se o índice
  não bater exatamente com `panel.index`; não retorna nada (nem lança) se estiver tudo
  certo. Consumida pelo harness (passo futuro) **antes** de `normalizar_cross_sectional`.

- [ ] **Step 1: Write the failing test**

Adicionar em `tests/mega_brain/test_contract.py`, ao final do arquivo:

```python
def test_validar_formato_saida_aceita_indice_correto():
    panel = _painel_sintetico()
    resultado = panel["preco"].copy()

    contract.validar_formato_saida(resultado, panel)  # não deve lançar


def test_validar_formato_saida_rejeita_indice_incompleto():
    panel = _painel_sintetico()
    resultado = panel["preco"].iloc[:-1]  # falta a última linha

    with pytest.raises(ValueError, match="índice"):
        contract.validar_formato_saida(resultado, panel)


def test_validar_formato_saida_rejeita_dataframe_em_vez_de_series():
    panel = _painel_sintetico()
    resultado = panel[["preco"]]  # DataFrame, não Series

    with pytest.raises(ValueError, match="Series"):
        contract.validar_formato_saida(resultado, panel)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/mega_brain/test_contract.py -v`
Expected: os 3 testes novos FAIL com `AttributeError: module 'mega_brain.contract' has
no attribute 'validar_formato_saida'`; os 3 testes anteriores continuam PASS.

- [ ] **Step 3: Write minimal implementation**

Em `mega_brain/contract.py`, adicionar `Any` ao import de `typing` e a função ao final do
arquivo:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import pandas as pd


@dataclass(frozen=True)
class CandidateMetadata:
    """Metadata de uma candidata a feature, produzida por uma das rotas de geração.

    ``code`` é o único campo executado (via exec); ``justificativa`` nunca entra
    na execução — existe só para o metadata salvo em candidates/.
    """

    code: str
    justificativa: str
    rota: Literal["structured", "dspy"]


def normalizar_cross_sectional(raw: pd.Series) -> pd.Series:
    """Padroniza (z-score) o sinal bruto de uma feature, por data, cross-sectionalmente.

    Datas em que o desvio padrão entre ativos é zero (ou indefinido, com menos de
    dois valores não-nulos) ficam com NaN nessa data inteira, em vez de gerar inf
    por divisão por zero.
    """

    def _zscore(grupo: pd.Series) -> pd.Series:
        desvio = grupo.std()
        if desvio == 0 or pd.isna(desvio):
            return pd.Series(float("nan"), index=grupo.index)
        return (grupo - grupo.mean()) / desvio

    return raw.groupby(level="data").transform(_zscore)


def validar_formato_saida(resultado: Any, panel: pd.DataFrame) -> None:
    """Valida que o retorno de compute_feature respeita o contrato de saída.

    Deve rodar antes de normalizar_cross_sectional — nunca normalizar um
    retorno que ainda não passou por esta validação.
    """
    if not isinstance(resultado, pd.Series):
        raise ValueError(
            "compute_feature deve retornar pd.Series, retornou "
            f"{type(resultado).__name__}"
        )
    if not resultado.index.equals(panel.index):
        faltando = panel.index.difference(resultado.index)
        sobrando = resultado.index.difference(panel.index)
        raise ValueError(
            "índice do retorno de compute_feature não bate com panel.index "
            f"(faltando={len(faltando)} linha(s), sobrando={len(sobrando)} linha(s))"
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/mega_brain/test_contract.py -v`
Expected: PASS (6 passed).

- [ ] **Step 5: Commit**

```bash
git add mega_brain/contract.py tests/mega_brain/test_contract.py
git commit -m "feat(mega_brain): validar_formato_saida (checagem de contrato de saída)"
```
