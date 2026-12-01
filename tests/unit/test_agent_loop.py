"""Testes unitários do Agent Loop explícito, recuperação de falhas, limite e CLI."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AIMessage
from pydantic import BaseModel

from accounting_agent.agents.loop import AccountingAgent
from accounting_agent.agents.planner import AccountingPlanner
from accounting_agent.agents.schemas import AgentStatus, EtapaPlano, PlanoContabil
from accounting_agent.cli import main as cli_main
from accounting_agent.config import Settings
from accounting_agent.domain.repositories import ChartOfAccountsRepository, LedgerRepository
from accounting_agent.llm.factory import FallbackLLMRunner, LLMFactory
from accounting_agent.llm.schemas import ProviderSpec
from accounting_agent.tools import build_accounting_tools


def _plano_operacao_a(*, ausentes: list[str] | None = None) -> PlanoContabil:
    return PlanoContabil(
        operacao_identificada="Pagamento do aluguel do escritório referente a novembro de 2026",
        valor_identificado=None if ausentes else "2500.00",
        meio_pagamento_ou_recebimento="transferência bancária",
        intencao_contabil="Debitar despesa de aluguel e creditar conta bancária.",
        informacoes_ausentes=ausentes or [],
        etapas=[
            EtapaPlano(
                ordem=1,
                acao="Consultar contas de aluguel e banco no plano de contas.",
                ferramenta_sugerida="consultar_plano_de_contas",
                objetivo="Descobrir os códigos oficiais das contas.",
            ),
            EtapaPlano(
                ordem=2,
                acao="Registrar o lançamento contábil em partidas dobradas.",
                ferramenta_sugerida="registrar_lancamento",
                objetivo="Validar e persistir o lançamento.",
            ),
        ],
    )


class _ScriptedFakeModel:
    """Fake determinístico de ChatOpenAI para testar sequências do Agent Loop."""

    def __init__(self, plan: PlanoContabil, responses: Sequence[AIMessage]) -> None:
        self._plan = plan
        self._responses = list(responses)
        self._cursor = 0

    def with_structured_output(self, schema: type[BaseModel]) -> Any:
        plan = self._plan

        class _Structured:
            def invoke(self, _messages: Any) -> PlanoContabil:
                return plan

        return _Structured()

    def bind_tools(self, _tools: list[Any]) -> Any:
        outer = self

        class _Bound:
            def invoke(self, _messages: Any) -> AIMessage:
                if outer._cursor < len(outer._responses):
                    msg = outer._responses[outer._cursor]
                    outer._cursor += 1
                    return msg
                return outer._responses[-1]

        return _Bound()


def _build_agent(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
    plan: PlanoContabil,
    responses: Sequence[AIMessage],
    *,
    max_iterations: int = 8,
) -> AccountingAgent:
    settings = Settings(_env_file=None, openai_api_key="sk-test")
    fake_model = _ScriptedFakeModel(plan, responses)

    def builder(_spec: ProviderSpec, _cfg: Settings) -> _ScriptedFakeModel:
        return fake_model

    runner = FallbackLLMRunner(LLMFactory(settings, model_builder=builder))
    planner = AccountingPlanner(runner)
    tools = build_accounting_tools(chart_repo, ledger_repo)
    return AccountingAgent(
        planner=planner,
        llm_runner=runner,
        tools=tools,
        max_iterations=max_iterations,
    )


def test_agent_loop_fluxo_completo_operacao_a(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "tc_1",
                    "name": "consultar_plano_de_contas",
                    "args": {"termo": "aluguel"},
                },
                {
                    "id": "tc_2",
                    "name": "consultar_plano_de_contas",
                    "args": {"termo": "bancos"},
                },
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "tc_3",
                    "name": "registrar_lancamento",
                    "args": {
                        "partidas": [
                            {"codigo_conta": "4.1.2", "tipo": "debito", "valor": "2500.00"},
                            {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "2500.00"},
                        ],
                        "historico": (
                            "Pagamento do aluguel do escritório referente a novembro de 2026 "
                            "por transferência bancária."
                        ),
                        "justificativa": (
                            "Débito em Despesa com aluguel e crédito em Bancos conta movimento."
                        ),
                    },
                }
            ],
        ),
        AIMessage(content="Lançamento registrado: D 4.1.2 / C 1.1.2 no valor de R$ 2.500,00."),
    ]
    agent = _build_agent(chart_repo, ledger_repo, _plano_operacao_a(), responses)
    trace = agent.executar(
        "Pagamento do aluguel do escritório referente a novembro de 2026, "
        "R$ 2.500,00, transferência."
    )

    assert trace.status_final is AgentStatus.COMPLETED
    assert trace.plano is not None
    assert trace.iteracoes_executadas == 3
    assert len(trace.chamadas_ferramentas) == 3
    assert trace.lancamento_registrado is not None
    assert trace.lancamento_registrado["total_debitos"] == "2500.00"
    assert len(ledger_repo.listar()) == 1


def test_agent_loop_recupera_de_erro_de_validacao(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    responses = [
        # 1ª tentativa com conta inexistente e desequilibrada -> rejeitada pelo domínio
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "tc_err",
                    "name": "registrar_lancamento",
                    "args": {
                        "partidas": [
                            {"codigo_conta": "9.9.9", "tipo": "debito", "valor": "2500.00"},
                            {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "2000.00"},
                        ],
                        "historico": "Tentativa inicial incorreta.",
                        "justificativa": "Vai ser rejeitada pelo validador.",
                    },
                }
            ],
        ),
        # Agente consulta o plano de contas após o erro
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "tc_lookup",
                    "name": "consultar_plano_de_contas",
                    "args": {"listar_todas": True},
                }
            ],
        ),
        # Agente corrige e registra com sucesso
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "tc_ok",
                    "name": "registrar_lancamento",
                    "args": {
                        "partidas": [
                            {"codigo_conta": "4.1.2", "tipo": "debito", "valor": "2500.00"},
                            {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "2500.00"},
                        ],
                        "historico": "Pagamento do aluguel referente a novembro de 2026.",
                        "justificativa": "Corrigido após consulta ao plano de contas.",
                    },
                }
            ],
        ),
        AIMessage(content="Erro corrigido e lançamento registrado com sucesso."),
    ]
    agent = _build_agent(chart_repo, ledger_repo, _plano_operacao_a(), responses)
    trace = agent.executar("Pagamento de aluguel R$ 2.500,00 via transferência.")

    assert trace.status_final is AgentStatus.COMPLETED
    assert len(trace.erros_recuperados) == 1
    assert trace.chamadas_ferramentas[0].sucesso is False
    assert trace.chamadas_ferramentas[2].sucesso is True
    assert len(ledger_repo.listar()) == 1


def test_agent_loop_respeita_limite_de_iteracoes_sem_persistir(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    loop_infinito = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "tc_loop",
                    "name": "consultar_plano_de_contas",
                    "args": {"termo": "aluguel"},
                }
            ],
        )
    ]
    agent = _build_agent(
        chart_repo,
        ledger_repo,
        _plano_operacao_a(),
        loop_infinito,
        max_iterations=3,
    )
    trace = agent.executar("Pagamento de aluguel R$ 2.500,00.")

    assert trace.status_final is AgentStatus.FAILED_MAX_ITERATIONS
    assert trace.iteracoes_executadas == 3
    assert trace.lancamento_registrado is None
    assert ledger_repo.listar() == []


def test_agent_loop_interrompe_em_erro_repetido_identico(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    chamada_invalida = AIMessage(
        content="",
        tool_calls=[
            {
                "id": "tc_bad",
                "name": "registrar_lancamento",
                "args": {
                    "partidas": [
                        {"codigo_conta": "9.9.9", "tipo": "debito", "valor": "100.00"},
                        {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "100.00"},
                    ],
                    "historico": "Lançamento com conta inexistente.",
                    "justificativa": "Teste de repetição.",
                },
            }
        ],
    )
    agent = _build_agent(
        chart_repo,
        ledger_repo,
        _plano_operacao_a(),
        [chamada_invalida, chamada_invalida],
        max_iterations=8,
    )
    trace = agent.executar("Operação teste.")

    assert trace.status_final is AgentStatus.FAILED_REPEATED_ERROR
    assert trace.iteracoes_executadas == 2
    assert ledger_repo.listar() == []


def test_agent_loop_bloqueia_alucinacao_de_conclusao_sem_registro(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    # LLM diz que registrou, mas nunca chamou registrar_lancamento
    responses = [
        AIMessage(content="Pronto! Lançamento registrado com sucesso."),
        AIMessage(content="Confirmo novamente que já está registrado."),
    ]
    agent = _build_agent(chart_repo, ledger_repo, _plano_operacao_a(), responses)
    trace = agent.executar("Pagamento de aluguel R$ 2.500,00.")

    assert trace.status_final is AgentStatus.FAILED_INCOMPLETE
    assert trace.lancamento_registrado is None
    assert ledger_repo.listar() == []


def test_agent_loop_encerra_com_failed_missing_info_quando_faltam_dados(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    responses = [
        AIMessage(content="Não é possível registrar: falta informar o valor do aluguel."),
    ]
    agent = _build_agent(
        chart_repo,
        ledger_repo,
        _plano_operacao_a(ausentes=["valor da operação"]),
        responses,
    )
    trace = agent.executar("Paguei o aluguel do escritório por transferência bancária.")

    assert trace.status_final is AgentStatus.FAILED_MISSING_INFO
    assert ledger_repo.listar() == []


def test_cli_retorna_codigo_2_sem_credenciais(monkeypatch: Any) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)

    # Garante que não lê um .env eventual do diretório durante o teste
    monkeypatch.setattr(
        "accounting_agent.cli.get_settings",
        lambda: Settings(_env_file=None, openai_api_key=None, openrouter_api_key=None),
    )
    exit_code = cli_main(["Pagamento de aluguel R$ 2.500,00."])
    assert exit_code == 2
