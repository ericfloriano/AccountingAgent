"""Testes unitários do Planner e garantia de ausência do plano de contas no prompt."""

from __future__ import annotations

from typing import Any

import pytest
from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from accounting_agent.agents.planner import AccountingPlanner
from accounting_agent.agents.prompts import EXECUTOR_SYSTEM_PROMPT, PLANNER_SYSTEM_PROMPT
from accounting_agent.agents.schemas import EtapaPlano, PlanoContabil
from accounting_agent.config import Settings
from accounting_agent.llm.factory import FallbackLLMRunner, LLMFactory
from accounting_agent.llm.schemas import ProviderSpec


class _CapturingStructuredModel:
    def __init__(self, plan: PlanoContabil, captured: list[list[BaseMessage]]) -> None:
        self._plan = plan
        self._captured = captured

    def with_structured_output(self, schema: type[BaseModel]) -> Any:
        assert schema is PlanoContabil

        class _Runnable:
            def __init__(self, outer: _CapturingStructuredModel) -> None:
                self._outer = outer

            def invoke(self, messages: list[BaseMessage]) -> PlanoContabil:
                self._outer._captured.append(messages)
                return self._outer._plan

        return _Runnable(self)


def test_prompts_nao_contem_plano_de_contas() -> None:
    termos_proibidos = [
        "1.1.1",
        "1.1.2",
        "1.1.3",
        "2.1.1",
        "3.1.1",
        "4.1.1",
        "4.1.2",
        "Bancos conta movimento",
        "Despesa com aluguel",
        "Despesa com material de escritório",
    ]
    for prompt in (PLANNER_SYSTEM_PROMPT, EXECUTOR_SYSTEM_PROMPT):
        for termo in termos_proibidos:
            assert termo not in prompt, f"Termo do plano de contas vazou no prompt: {termo}"


def test_planner_gera_plano_estruturado_e_valida_entrada_vazia() -> None:
    plano_esperado = PlanoContabil(
        operacao_identificada="Pagamento de aluguel do escritório (nov/2026)",
        valor_identificado="2500.00",
        meio_pagamento_ou_recebimento="transferência bancária",
        intencao_contabil="Reconhecer despesa de aluguel com saída de conta bancária.",
        informacoes_ausentes=[],
        etapas=[
            EtapaPlano(
                ordem=1,
                acao="Consultar contas de despesa de aluguel e banco no plano de contas.",
                ferramenta_sugerida="consultar_plano_de_contas",
                objetivo="Obter códigos exatos das contas.",
            ),
            EtapaPlano(
                ordem=2,
                acao="Registrar lançamento de partidas dobradas no valor de R$ 2.500,00.",
                ferramenta_sugerida="registrar_lancamento",
                objetivo="Validar deterministicamente e persistir o lançamento.",
            ),
        ],
    )
    captured_messages: list[list[BaseMessage]] = []
    settings = Settings(_env_file=None, openai_api_key="sk-test")

    def builder(_spec: ProviderSpec, _cfg: Settings) -> _CapturingStructuredModel:
        return _CapturingStructuredModel(plano_esperado, captured_messages)

    runner = FallbackLLMRunner(LLMFactory(settings, model_builder=builder))
    planner = AccountingPlanner(runner)

    result = planner.planejar(
        "Pagamento do aluguel do escritório referente a novembro de 2026, "
        "R$ 2.500,00, transferência."
    )
    assert result.output == plano_esperado
    assert len(result.output.etapas) == 2
    assert len(captured_messages) == 1

    with pytest.raises(ValueError, match="vazia"):
        planner.planejar("   ")
