"""Teste de integração ponta a ponta da Operação A com LLM real."""

from __future__ import annotations

import pytest

from accounting_agent.agents import AccountingAgent, AccountingPlanner, AgentStatus
from accounting_agent.config import get_settings
from accounting_agent.domain.repositories import ChartOfAccountsRepository, LedgerRepository
from accounting_agent.llm.factory import FallbackLLMRunner, LLMFactory
from accounting_agent.tools import build_accounting_tools


@pytest.mark.integration
def test_operacao_a_end_to_end_live(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    settings = get_settings()
    if not settings.has_openai_credentials and not settings.has_openrouter_credentials:
        pytest.skip("Credenciais de LLM ausentes no ambiente/.env.")

    runner = FallbackLLMRunner(LLMFactory(settings))
    planner = AccountingPlanner(runner)
    tools = build_accounting_tools(chart_repo, ledger_repo)
    agent = AccountingAgent(
        planner=planner,
        llm_runner=runner,
        tools=tools,
        max_iterations=settings.agent_max_iterations,
    )

    trace = agent.executar(
        "Pagamento do aluguel do escritório referente a novembro de 2026, "
        "no valor de R$ 2.500,00, por transferência bancária."
    )

    assert trace.status_final is AgentStatus.COMPLETED
    assert trace.plano is not None
    assert trace.lancamento_registrado is not None
    assert trace.lancamento_registrado["total_debitos"] == "2500.00"
    assert trace.lancamento_registrado["total_creditos"] == "2500.00"
    partidas = trace.lancamento_registrado["partidas"]
    codigos_tipos = {(p["codigo_conta"], p["tipo"]) for p in partidas}
    assert ("4.1.2", "debito") in codigos_tipos
    assert ("1.1.2", "credito") in codigos_tipos
    assert len(ledger_repo.listar()) == 1
