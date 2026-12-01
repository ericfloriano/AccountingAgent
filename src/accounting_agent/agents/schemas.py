"""Schemas Pydantic do Planner, estado de execução e rastreabilidade do Agent Loop."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from accounting_agent.llm.schemas import FallbackEvent


class EtapaPlano(BaseModel):
    """Etapa individual ordenada gerada pelo Planner antes da execução."""

    ordem: int = Field(..., ge=1, description="Número sequencial da etapa começando em 1.")
    acao: str = Field(..., min_length=3, description="Descrição objetiva do que fazer na etapa.")
    ferramenta_sugerida: Literal[
        "consultar_plano_de_contas",
        "registrar_lancamento",
        "nenhuma",
    ] = Field(..., description="Ferramenta esperada para a etapa, ou 'nenhuma'.")
    objetivo: str = Field(
        ...,
        min_length=3,
        description="Resultado esperado ou informação que a etapa deve confirmar.",
    )


class PlanoContabil(BaseModel):
    """Plano estruturado produzido pelo Planner via with_structured_output()."""

    operacao_identificada: str = Field(
        ...,
        min_length=3,
        description="Resumo objetivo da operação contábil descrita pelo usuário.",
    )
    valor_identificado: str | None = Field(
        default=None,
        description="Valor monetário identificado no texto (ex: '2500.00') ou None se ausente.",
    )
    meio_pagamento_ou_recebimento: str | None = Field(
        default=None,
        description=(
            "Meio de pagamento/recebimento informado (ex: transferência bancária, dinheiro)."
        ),
    )
    intencao_contabil: str = Field(
        ...,
        min_length=5,
        description=(
            "Natureza contábil esperada em termos conceituais "
            "(ex: despesa de aluguel contra conta bancária), sem inventar códigos de conta."
        ),
    )
    informacoes_ausentes: list[str] = Field(
        default_factory=list,
        description="Lista de informações essenciais ausentes na solicitação, se houver.",
    )
    etapas: list[EtapaPlano] = Field(
        ...,
        min_length=2,
        description="Lista ordenada de etapas que o agente deve executar.",
    )


class RegistroChamadaFerramenta(BaseModel):
    """Auditoria de cada invocação de ferramenta executada pelo Agent Loop."""

    iteracao: int
    tool_call_id: str
    nome: str
    argumentos: dict[str, Any]
    sucesso: bool
    resultado: dict[str, Any]
    erro: str | None = None
    duracao_ms: int


class IteracaoTrace(BaseModel):
    """Registro resumido de uma iteração do Agent Loop."""

    iteracao: int
    provedor: str
    modelo: str
    tool_calls_solicitadas: list[str] = Field(default_factory=list)
    resumo_resposta: str | None = None


class AgentStatus(StrEnum):
    """Status finais possíveis e explícitos do Agent Loop."""

    COMPLETED = "completed"
    FAILED_MAX_ITERATIONS = "failed_max_iterations"
    FAILED_MISSING_INFO = "failed_missing_info"
    FAILED_REPEATED_ERROR = "failed_repeated_error"
    FAILED_LLM_UNAVAILABLE = "failed_llm_unavailable"
    FAILED_INCOMPLETE = "failed_incomplete"


class ExecutionTrace(BaseModel):
    """Trilha completa e serializável de auditoria de uma execução do AccountingAgent."""

    run_id: UUID
    timestamp_inicio_utc: datetime
    timestamp_fim_utc: datetime | None = None
    solicitacao: str
    plano: PlanoContabil | None = None
    provedor_planner: str | None = None
    modelo_planner: str | None = None
    iteracoes_executadas: int = 0
    limite_iteracoes: int
    iteracoes: list[IteracaoTrace] = Field(default_factory=list)
    chamadas_ferramentas: list[RegistroChamadaFerramenta] = Field(default_factory=list)
    eventos_fallback: list[FallbackEvent] = Field(default_factory=list)
    erros_recuperados: list[str] = Field(default_factory=list)
    validacao_final: dict[str, Any] | None = None
    lancamento_registrado: dict[str, Any] | None = None
    status_final: AgentStatus
    resposta_final: str
