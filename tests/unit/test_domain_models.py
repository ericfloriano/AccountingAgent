"""Testes unitários dos modelos de domínio e configuração."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from accounting_agent.config import ConfigurationError, Settings
from accounting_agent.domain.models import (
    PartidaContabil,
    TipoPartida,
    parse_monetary_decimal,
)


def test_parse_monetary_decimal_aceita_formatos_validos() -> None:
    assert parse_monetary_decimal(Decimal("2500.00")) == Decimal("2500.00")
    assert parse_monetary_decimal("2500.00") == Decimal("2500.00")
    assert parse_monetary_decimal("2.500,00") == Decimal("2500.00")
    assert parse_monetary_decimal("R$ 480,00") == Decimal("480.00")
    assert parse_monetary_decimal(1200) == Decimal("1200")


@pytest.mark.parametrize("valor_invalido", [2500.0, 0.1, True, False, "", "abc", "NaN", "Infinity"])
def test_parse_monetary_decimal_rejeita_float_bool_e_invalidos(valor_invalido: object) -> None:
    with pytest.raises(ValueError):
        parse_monetary_decimal(valor_invalido)


def test_partida_contabil_rejeita_float() -> None:
    with pytest.raises(ValidationError, match="nunca float"):
        PartidaContabil(codigo_conta="4.1.2", tipo=TipoPartida.DEBITO, valor=2500.0)  # type: ignore[arg-type]


def test_settings_mascara_segredos_e_valida_ausencia_de_provedores() -> None:
    settings_vazio = Settings(
        _env_file=None,
        openai_api_key="",
        openrouter_api_key="",
        openrouter_model="",
    )
    assert not settings_vazio.has_openai_credentials
    assert not settings_vazio.has_openrouter_credentials
    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        settings_vazio.validate_llm_configuration()

    settings_com_chave = Settings(
        _env_file=None,
        openai_api_key="sk-fake-secret-value-12345",
    )
    assert settings_com_chave.has_openai_credentials
    assert "sk-fake-secret-value-12345" not in repr(settings_com_chave)
    assert "sk-fake-secret-value-12345" not in str(settings_com_chave)
    assert settings_com_chave.agent_max_iterations == 8
