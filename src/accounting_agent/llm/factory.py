"""Factory de LLM e executor com fallback auditável OpenAI -> OpenRouter."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, Literal, TypeVar

import openai
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, ValidationError

from accounting_agent.config import ConfigurationError, Settings
from accounting_agent.domain.repositories import ChartOfAccountsError, LedgerStorageError
from accounting_agent.llm.schemas import (
    FallbackEvent,
    LLMInvocationResult,
    ProviderName,
    ProviderSpec,
)

logger = logging.getLogger(__name__)

TModel = TypeVar("TModel", bound=BaseModel)
_SECRET_LIKE_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|or-[A-Za-z0-9_\-]{8,})")


class LLMUnavailableError(Exception):
    """Erro lançado quando todos os provedores/modelos elegíveis falham."""

    def __init__(self, message: str, fallback_events: list[FallbackEvent] | None = None) -> None:
        super().__init__(message)
        self.fallback_events: list[FallbackEvent] = list(fallback_events or [])


def _sanitize_error_message(exc: Exception) -> str:
    """Remove possíveis tokens de segredo e limita o tamanho da mensagem de erro."""
    text = _SECRET_LIKE_RE.sub("[REDACTED]", str(exc)).strip()
    if len(text) > 220:
        return text[:217] + "..."
    return text or type(exc).__name__


def _classify_fallback_error(
    exc: Exception,
    *,
    structured_output: bool,
) -> tuple[bool, bool, str]:
    """Classifica se uma exceção deve acionar fallback.

    Retorna (should_fallback, skip_same_provider, motivo_legivel).
    Nunca mascara erros de domínio ou configuração.
    """
    if isinstance(exc, (ConfigurationError, ChartOfAccountsError, LedgerStorageError)):
        return False, False, ""

    if isinstance(exc, openai.AuthenticationError):
        return True, True, "Falha de autenticação (HTTP 401) no provedor."

    if isinstance(exc, openai.PermissionDeniedError):
        return True, False, f"Acesso negado ao modelo (HTTP 403): {_sanitize_error_message(exc)}"

    if isinstance(exc, openai.NotFoundError):
        return (
            True,
            False,
            f"Modelo indisponível ou não encontrado (HTTP 404): {_sanitize_error_message(exc)}",
        )

    if isinstance(exc, openai.RateLimitError):
        return (
            True,
            False,
            f"Limite de taxa/cota excedido (HTTP 429): {_sanitize_error_message(exc)}",
        )

    if isinstance(exc, (openai.APITimeoutError, TimeoutError)):
        return True, False, f"Timeout na chamada ao provedor: {_sanitize_error_message(exc)}"

    if isinstance(exc, openai.APIConnectionError):
        return True, False, f"Falha de conexão com o provedor: {_sanitize_error_message(exc)}"

    if isinstance(exc, openai.InternalServerError):
        return True, False, f"Erro interno do provedor (HTTP 5xx): {_sanitize_error_message(exc)}"

    if isinstance(exc, openai.BadRequestError):
        return (
            True,
            False,
            f"Requisição rejeitada pelo modelo/provedor (HTTP 400): {_sanitize_error_message(exc)}",
        )

    if isinstance(exc, openai.APIStatusError):
        status = getattr(exc, "status_code", None)
        if status is not None and (status >= 500 or status in {408, 429}):
            return True, False, f"Erro HTTP {status}: {_sanitize_error_message(exc)}"
        return False, False, ""

    if structured_output and isinstance(exc, (OutputParserException, ValidationError, ValueError)):
        return (
            True,
            False,
            f"Falha de saída estruturada ({type(exc).__name__}): {_sanitize_error_message(exc)}",
        )

    return False, False, ""


def _default_chat_model_builder(spec: ProviderSpec, settings: Settings) -> ChatOpenAI:
    """Constrói uma instância real de ChatOpenAI para OpenAI ou OpenRouter."""
    if spec.provider is ProviderName.OPENAI:
        if not settings.openai_api_key:
            raise ConfigurationError("OPENAI_API_KEY ausente ao construir cliente OpenAI.")
        return ChatOpenAI(
            model=spec.model,
            api_key=settings.openai_api_key.get_secret_value(),
            timeout=settings.llm_timeout_seconds,
            max_tokens=settings.llm_max_tokens,
            max_retries=0,
        )

    if spec.provider is ProviderName.OPENROUTER:
        if not settings.openrouter_api_key:
            raise ConfigurationError("OPENROUTER_API_KEY ausente ao construir cliente OpenRouter.")
        return ChatOpenAI(
            model=spec.model,
            api_key=settings.openrouter_api_key.get_secret_value(),
            base_url=settings.openrouter_base_url,
            timeout=settings.llm_timeout_seconds,
            max_tokens=settings.llm_max_tokens,
            max_retries=0,
        )

    raise ConfigurationError(f"Provedor não suportado: {spec.provider}")


class LLMFactory:
    """Resolve a cadeia de provedores disponíveis e constrói clientes ChatOpenAI."""

    def __init__(
        self,
        settings: Settings,
        model_builder: Callable[[ProviderSpec, Settings], Any] | None = None,
    ) -> None:
        self._settings = settings
        self._model_builder = model_builder or _default_chat_model_builder

    def build_provider_chain(self) -> list[ProviderSpec]:
        """Monta a cadeia ordenada de fallback pulando provedores sem credenciais."""
        chain: list[ProviderSpec] = []

        if self._settings.has_openai_credentials:
            primary = self._settings.openai_primary_model
            fallback = self._settings.openai_fallback_model
            if primary:
                chain.append(ProviderSpec(provider=ProviderName.OPENAI, model=primary))
            if fallback and fallback != primary:
                chain.append(ProviderSpec(provider=ProviderName.OPENAI, model=fallback))
        else:
            logger.info("Provedor OpenAI ignorado: OPENAI_API_KEY não configurada.")

        if self._settings.has_openrouter_credentials and self._settings.openrouter_model:
            chain.append(
                ProviderSpec(
                    provider=ProviderName.OPENROUTER,
                    model=self._settings.openrouter_model,
                )
            )
        else:
            logger.info(
                "Provedor OpenRouter ignorado: OPENROUTER_API_KEY ou OPENROUTER_MODEL ausentes."
            )

        if not chain:
            self._settings.validate_llm_configuration()
            raise ConfigurationError("Nenhum modelo elegível na cadeia de provedores de LLM.")

        return chain

    def create_model(self, spec: ProviderSpec) -> Any:
        """Instancia um modelo de chat para o ProviderSpec especificado."""
        return self._model_builder(spec, self._settings)


class FallbackLLMRunner:
    """Executa chamadas estruturadas e com tools percorrendo a cadeia de fallback."""

    def __init__(self, factory: LLMFactory) -> None:
        self._factory = factory
        self._chain = factory.build_provider_chain()

    @property
    def provider_chain(self) -> list[ProviderSpec]:
        return list(self._chain)

    def invoke_structured(
        self,
        messages: Sequence[BaseMessage],
        schema: type[TModel],
        *,
        etapa: Literal["planner", "agent_loop"] = "planner",
        iteracao: int | None = None,
    ) -> LLMInvocationResult[TModel]:
        """Invoca o LLM preservando with_structured_output(schema) com fallback auditável."""
        fallback_events: list[FallbackEvent] = []
        skipped_providers: set[ProviderName] = set()

        for idx, spec in enumerate(self._chain):
            if spec.provider in skipped_providers:
                continue

            try:
                model = self._factory.create_model(spec)
                structured_runnable = model.with_structured_output(schema)
                raw_result = structured_runnable.invoke(list(messages))
                if isinstance(raw_result, schema):
                    parsed = raw_result
                elif isinstance(raw_result, dict):
                    parsed = schema.model_validate(raw_result)
                else:
                    raise ValueError(
                        f"Retorno inesperado de with_structured_output: {type(raw_result).__name__}"
                    )
                return LLMInvocationResult(
                    output=parsed,
                    provider=spec.provider.value,
                    model=spec.model,
                    fallback_events=fallback_events,
                )
            except Exception as exc:
                should_fallback, skip_same_provider, reason = _classify_fallback_error(
                    exc, structured_output=True
                )
                if not should_fallback:
                    raise

                if skip_same_provider:
                    skipped_providers.add(spec.provider)

                next_spec = self._find_next_spec(idx, skipped_providers)
                event = FallbackEvent(
                    etapa=etapa,
                    iteracao=iteracao,
                    provedor_origem=spec.provider.value,
                    modelo_origem=spec.model,
                    motivo=reason,
                    provedor_destino=next_spec.provider.value if next_spec else None,
                    modelo_destino=next_spec.model if next_spec else None,
                    timestamp_utc=datetime.now(UTC),
                )
                fallback_events.append(event)
                logger.warning(
                    "Fallback [%s] de %s:%s para %s — %s",
                    etapa,
                    spec.provider.value,
                    spec.model,
                    next_spec.label if next_spec else "nenhum",
                    reason,
                )

        raise LLMUnavailableError(
            "Todos os provedores/modelos configurados falharam ao gerar saída estruturada.",
            fallback_events=fallback_events,
        )

    def invoke_with_tools(
        self,
        messages: Sequence[BaseMessage],
        tools: Sequence[BaseTool],
        *,
        etapa: Literal["planner", "agent_loop"] = "agent_loop",
        iteracao: int | None = None,
    ) -> LLMInvocationResult[AIMessage]:
        """Invoca o LLM preservando bind_tools(tools) com fallback auditável."""
        fallback_events: list[FallbackEvent] = []
        skipped_providers: set[ProviderName] = set()

        for idx, spec in enumerate(self._chain):
            if spec.provider in skipped_providers:
                continue

            try:
                model = self._factory.create_model(spec)
                bound_model = model.bind_tools(list(tools))
                response = bound_model.invoke(list(messages))
                if not isinstance(response, AIMessage):
                    raise TypeError(
                        f"Esperado AIMessage de bind_tools().invoke(), obtido {type(response)!r}"
                    )
                return LLMInvocationResult(
                    output=response,
                    provider=spec.provider.value,
                    model=spec.model,
                    fallback_events=fallback_events,
                )
            except Exception as exc:
                should_fallback, skip_same_provider, reason = _classify_fallback_error(
                    exc, structured_output=False
                )
                if not should_fallback:
                    raise

                if skip_same_provider:
                    skipped_providers.add(spec.provider)

                next_spec = self._find_next_spec(idx, skipped_providers)
                event = FallbackEvent(
                    etapa=etapa,
                    iteracao=iteracao,
                    provedor_origem=spec.provider.value,
                    modelo_origem=spec.model,
                    motivo=reason,
                    provedor_destino=next_spec.provider.value if next_spec else None,
                    modelo_destino=next_spec.model if next_spec else None,
                    timestamp_utc=datetime.now(UTC),
                )
                fallback_events.append(event)
                logger.warning(
                    "Fallback [%s iter=%s] de %s:%s para %s — %s",
                    etapa,
                    iteracao,
                    spec.provider.value,
                    spec.model,
                    next_spec.label if next_spec else "nenhum",
                    reason,
                )

        raise LLMUnavailableError(
            "Todos os provedores/modelos configurados falharam na chamada com ferramentas.",
            fallback_events=fallback_events,
        )

    def _find_next_spec(
        self,
        current_index: int,
        skipped_providers: set[ProviderName],
    ) -> ProviderSpec | None:
        for candidate in self._chain[current_index + 1 :]:
            if candidate.provider not in skipped_providers:
                return candidate
        return None
