"""Schemas de rastreabilidade e configuração de provedores de LLM."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ProviderName(StrEnum):
    """Provedores suportados pela factory de LLM."""

    OPENAI = "openai"
    OPENROUTER = "openrouter"


class ProviderSpec(BaseModel):
    """Especificação imutável de um provedor/modelo na cadeia de fallback."""

    model_config = ConfigDict(frozen=True)

    provider: ProviderName
    model: str

    @property
    def label(self) -> str:
        return f"{self.provider.value}:{self.model}"


class FallbackEvent(BaseModel):
    """Registro auditável de uma falha e transição de fallback entre modelos/provedores."""

    model_config = ConfigDict(frozen=True)

    etapa: Literal["planner", "agent_loop"]
    iteracao: int | None = None
    provedor_origem: str
    modelo_origem: str
    motivo: str
    provedor_destino: str | None = None
    modelo_destino: str | None = None
    timestamp_utc: datetime


@dataclass(frozen=True)
class LLMInvocationResult[T]:
    """Resultado de uma invocação de LLM com metadados do provedor efetivamente usado."""

    output: T
    provider: str
    model: str
    fallback_events: list[FallbackEvent] = field(default_factory=list)
