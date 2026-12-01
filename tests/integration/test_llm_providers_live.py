"""Testes de integração com APIs reais de LLM (executados apenas com -m integration)."""

from __future__ import annotations

import pytest
from langchain_core.messages import HumanMessage

from accounting_agent.agents.schemas import PlanoContabil
from accounting_agent.config import get_settings
from accounting_agent.domain.repositories import ChartOfAccountsRepository, LedgerRepository
from accounting_agent.llm.factory import FallbackLLMRunner, LLMFactory
from accounting_agent.tools import build_accounting_tools


@pytest.mark.integration
def test_llm_real_suporta_structured_output_e_bind_tools(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    settings = get_settings()
    if not settings.has_openai_credentials and not settings.has_openrouter_credentials:
        pytest.skip("Credenciais de LLM ausentes no ambiente/.env.")

    factory = LLMFactory(settings)
    runner = FallbackLLMRunner(factory)

    plan_res = runner.invoke_structured(
        [
            HumanMessage(
                content=(
                    "Crie um plano para: pagamento do aluguel do escritório de novembro de 2026, "
                    "R$ 2.500,00, por transferência bancária."
                )
            )
        ],
        schema=PlanoContabil,
        etapa="planner",
    )
    assert isinstance(plan_res.output, PlanoContabil)
    assert len(plan_res.output.etapas) >= 2

    tools = build_accounting_tools(chart_repo, ledger_repo)
    tool_res = runner.invoke_with_tools(
        [
            HumanMessage(
                content=(
                    "Use a ferramenta consultar_plano_de_contas para buscar a conta de aluguel."
                )
            )
        ],
        tools=tools,
        etapa="agent_loop",
        iteracao=1,
    )
    assert tool_res.output is not None
