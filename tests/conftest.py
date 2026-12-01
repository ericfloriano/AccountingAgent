"""Fixtures compartilhadas entre os testes unitários."""

from __future__ import annotations

from pathlib import Path

import pytest

from accounting_agent.domain.repositories import ChartOfAccountsRepository, LedgerRepository

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OFFICIAL_CHART_PATH = PROJECT_ROOT / "data" / "plano_de_contas.json"


@pytest.fixture()
def chart_repo() -> ChartOfAccountsRepository:
    """Repositório apontando para o arquivo oficial data/plano_de_contas.json."""
    return ChartOfAccountsRepository(OFFICIAL_CHART_PATH)


@pytest.fixture()
def contas_mapa(chart_repo: ChartOfAccountsRepository):
    """Mapa {codigo: ContaContabil} carregado do plano de contas oficial."""
    return chart_repo.obter_mapa_por_codigo()


@pytest.fixture()
def ledger_repo(tmp_path: Path) -> LedgerRepository:
    """Repositório isolado de lançamentos em diretório temporário."""
    return LedgerRepository(tmp_path / "lancamentos.jsonl")
