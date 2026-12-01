"""Ferramentas de function calling do AccountingAgent."""

from langchain_core.tools import StructuredTool

from accounting_agent.domain.repositories import ChartOfAccountsRepository, LedgerRepository
from accounting_agent.tools.lancamentos import (
    executar_registro_lancamento,
    make_registrar_lancamento_tool,
)
from accounting_agent.tools.plano_contas import (
    executar_consulta_plano_de_contas,
    make_consultar_plano_de_contas_tool,
)


def build_accounting_tools(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> list[StructuredTool]:
    """Constrói e retorna a lista oficial de ferramentas do agente."""
    return [
        make_consultar_plano_de_contas_tool(chart_repo),
        make_registrar_lancamento_tool(chart_repo, ledger_repo),
    ]


__all__ = [
    "build_accounting_tools",
    "executar_consulta_plano_de_contas",
    "executar_registro_lancamento",
    "make_consultar_plano_de_contas_tool",
    "make_registrar_lancamento_tool",
]
