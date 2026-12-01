"""Planner do AccountingAgent usando with_structured_output()."""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from accounting_agent.agents.prompts import PLANNER_SYSTEM_PROMPT
from accounting_agent.agents.schemas import PlanoContabil
from accounting_agent.llm.factory import FallbackLLMRunner
from accounting_agent.llm.schemas import LLMInvocationResult


class AccountingPlanner:
    """Gera um PlanoContabil explícito e estruturado antes da execução das ferramentas."""

    def __init__(self, llm_runner: FallbackLLMRunner) -> None:
        self._llm_runner = llm_runner

    def planejar(self, solicitacao: str) -> LLMInvocationResult[PlanoContabil]:
        """Analisa a solicitação em texto livre e retorna o plano validado por Pydantic."""
        texto = solicitacao.strip()
        if not texto:
            raise ValueError("A solicitação contábil não pode ser vazia.")

        messages = [
            SystemMessage(content=PLANNER_SYSTEM_PROMPT),
            HumanMessage(content=f"Solicitação do usuário:\n{texto}"),
        ]
        return self._llm_runner.invoke_structured(
            messages=messages,
            schema=PlanoContabil,
            etapa="planner",
        )
