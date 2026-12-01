"""Testes unitários da LLMFactory e do FallbackLLMRunner (exclusivamente com fakes)."""

from __future__ import annotations

from typing import Any

import httpx
import openai
import pytest
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from accounting_agent.config import ConfigurationError, Settings
from accounting_agent.domain.repositories import ChartOfAccountsError
from accounting_agent.llm.factory import FallbackLLMRunner, LLMFactory, LLMUnavailableError
from accounting_agent.llm.schemas import ProviderName, ProviderSpec


class _DummyPlan(BaseModel):
    titulo: str


class _FakeRunnable:
    def __init__(self, outcome: Any) -> None:
        self._outcome = outcome

    def invoke(self, messages: Any) -> Any:
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


class _FakeChatModel:
    """Fake de ChatOpenAI preservando with_structured_output() e bind_tools()."""

    def __init__(self, outcome: Any, recorder: list[str], label: str) -> None:
        self._outcome = outcome
        self._recorder = recorder
        self._label = label

    def with_structured_output(self, schema: type[BaseModel]) -> _FakeRunnable:
        self._recorder.append(f"{self._label}:structured:{schema.__name__}")
        return _FakeRunnable(self._outcome)

    def bind_tools(self, tools: list[Any]) -> _FakeRunnable:
        self._recorder.append(f"{self._label}:tools:{len(tools)}")
        return _FakeRunnable(self._outcome)


def _http_response(status_code: int) -> httpx.Response:
    request = httpx.Request("POST", "https://api.example.test/v1/chat/completions")
    return httpx.Response(status_code=status_code, request=request)


def test_provider_chain_pula_provedores_sem_credenciais() -> None:
    only_openai = Settings(
        _env_file=None,
        openai_api_key="sk-test-openai",
        openai_primary_model="gpt-6-luna",
        openai_fallback_model="gpt-5-mini",
        openrouter_api_key=None,
        openrouter_model=None,
    )
    chain_oa = LLMFactory(only_openai).build_provider_chain()
    assert [s.label for s in chain_oa] == ["openai:gpt-6-luna", "openai:gpt-5-mini"]

    only_or = Settings(
        _env_file=None,
        openai_api_key=None,
        openrouter_api_key="or-test-key",
        openrouter_model="openai/gpt-4o-mini",
    )
    chain_or = LLMFactory(only_or).build_provider_chain()
    assert [s.label for s in chain_or] == ["openrouter:openai/gpt-4o-mini"]

    none_configured = Settings(_env_file=None, openai_api_key=None, openrouter_api_key=None)
    with pytest.raises(ConfigurationError):
        LLMFactory(none_configured).build_provider_chain()


def test_fallback_structured_output_em_404_e_output_parser_error() -> None:
    settings = Settings(
        _env_file=None,
        openai_api_key="sk-test-openai",
        openai_primary_model="gpt-6-luna",
        openai_fallback_model="gpt-5-mini",
        openrouter_api_key="or-test-openrouter",
        openrouter_model="openrouter/test-model",
    )
    calls: list[str] = []
    outcomes: dict[str, Any] = {
        "openai:gpt-6-luna": openai.NotFoundError(
            "model gpt-6-luna not found (token sk-secret123456789)",
            response=_http_response(404),
            body=None,
        ),
        "openai:gpt-5-mini": OutputParserException("JSON inválido"),
        "openrouter:openrouter/test-model": _DummyPlan(titulo="ok"),
    }

    def builder(spec: ProviderSpec, _cfg: Settings) -> _FakeChatModel:
        return _FakeChatModel(outcomes[spec.label], calls, spec.label)

    runner = FallbackLLMRunner(LLMFactory(settings, model_builder=builder))
    result = runner.invoke_structured([HumanMessage(content="teste")], _DummyPlan)

    assert result.output == _DummyPlan(titulo="ok")
    assert result.provider == ProviderName.OPENROUTER.value
    assert result.model == "openrouter/test-model"
    assert len(result.fallback_events) == 2
    assert result.fallback_events[0].modelo_origem == "gpt-6-luna"
    assert result.fallback_events[0].modelo_destino == "gpt-5-mini"
    assert "sk-secret123456789" not in result.fallback_events[0].motivo
    assert "[REDACTED]" in result.fallback_events[0].motivo
    assert result.fallback_events[1].modelo_origem == "gpt-5-mini"
    assert result.fallback_events[1].provedor_destino == "openrouter"
    assert calls == [
        "openai:gpt-6-luna:structured:_DummyPlan",
        "openai:gpt-5-mini:structured:_DummyPlan",
        "openrouter:openrouter/test-model:structured:_DummyPlan",
    ]


def test_auth_error_401_na_openai_pula_segundo_modelo_openai_e_vai_para_openrouter() -> None:
    settings = Settings(
        _env_file=None,
        openai_api_key="sk-invalid-key",
        openai_primary_model="gpt-6-luna",
        openai_fallback_model="gpt-5-mini",
        openrouter_api_key="or-valid-key",
        openrouter_model="openrouter/test-model",
    )
    calls: list[str] = []
    outcomes: dict[str, Any] = {
        "openai:gpt-6-luna": openai.AuthenticationError(
            "Invalid API key", response=_http_response(401), body=None
        ),
        "openai:gpt-5-mini": AIMessage(content="não deve ser chamado"),
        "openrouter:openrouter/test-model": AIMessage(content="ok openrouter"),
    }

    def builder(spec: ProviderSpec, _cfg: Settings) -> _FakeChatModel:
        return _FakeChatModel(outcomes[spec.label], calls, spec.label)

    runner = FallbackLLMRunner(LLMFactory(settings, model_builder=builder))
    result = runner.invoke_with_tools([HumanMessage(content="olá")], tools=[])

    assert result.provider == "openrouter"
    assert result.output.content == "ok openrouter"
    assert "openai:gpt-5-mini:tools:0" not in calls
    assert len(result.fallback_events) == 1
    assert result.fallback_events[0].provedor_destino == "openrouter"


def test_nao_aciona_fallback_para_erro_de_dominio() -> None:
    settings = Settings(
        _env_file=None,
        openai_api_key="sk-test-key",
        openai_primary_model="gpt-6-luna",
        openai_fallback_model="gpt-5-mini",
    )
    calls: list[str] = []

    def builder(spec: ProviderSpec, _cfg: Settings) -> _FakeChatModel:
        return _FakeChatModel(ChartOfAccountsError("erro de domínio"), calls, spec.label)

    runner = FallbackLLMRunner(LLMFactory(settings, model_builder=builder))
    with pytest.raises(ChartOfAccountsError):
        runner.invoke_with_tools([HumanMessage(content="olá")], tools=[])

    assert len(calls) == 1


def test_todos_provedores_falham_lanca_llm_unavailable_com_eventos() -> None:
    settings = Settings(
        _env_file=None,
        openai_api_key="sk-test-key",
        openai_primary_model="gpt-6-luna",
        openai_fallback_model="gpt-5-mini",
    )
    calls: list[str] = []

    def builder(spec: ProviderSpec, _cfg: Settings) -> _FakeChatModel:
        err = openai.RateLimitError("429", response=_http_response(429), body=None)
        return _FakeChatModel(err, calls, spec.label)

    runner = FallbackLLMRunner(LLMFactory(settings, model_builder=builder))
    with pytest.raises(LLMUnavailableError) as exc_info:
        runner.invoke_with_tools([HumanMessage(content="olá")], tools=[])

    assert len(exc_info.value.fallback_events) == 2
    assert exc_info.value.fallback_events[-1].provedor_destino is None
