"""Configuração da aplicação baseada em variáveis de ambiente e arquivo .env."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigurationError(Exception):
    """Erro lançado quando a configuração obrigatória do ambiente está ausente ou inválida."""


class Settings(BaseSettings):
    """Configurações centrais do AccountingAgent 0.4."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # OpenAI (prioridade 1 e 2)
    openai_api_key: SecretStr | None = Field(default=None)
    openai_primary_model: str = Field(default="gpt-6-luna")
    openai_fallback_model: str = Field(default="gpt-5-mini")

    # OpenRouter (prioridade 3)
    openrouter_api_key: SecretStr | None = Field(default=None)
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1")
    openrouter_model: str | None = Field(default=None)

    # Execução do LLM e do Agent Loop
    llm_timeout_seconds: int = Field(default=45, ge=5, le=300)
    llm_max_tokens: int = Field(default=1024, ge=128, le=16384)
    agent_max_iterations: int = Field(default=8, ge=1, le=20)

    # Caminhos de dados
    chart_of_accounts_path: Path = Field(default=Path("data/plano_de_contas.json"))
    ledger_path: Path = Field(default=Path("data/lancamentos.jsonl"))

    @field_validator("openai_api_key", "openrouter_api_key", mode="before")
    @classmethod
    def _empty_secret_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator(
        "openrouter_model", "openai_primary_model", "openai_fallback_model", mode="before"
    )
    @classmethod
    def _strip_optional_str(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @property
    def has_openai_credentials(self) -> bool:
        """Retorna True se OPENAI_API_KEY estiver configurada e não vazia."""
        return bool(self.openai_api_key and self.openai_api_key.get_secret_value().strip())

    @property
    def has_openrouter_credentials(self) -> bool:
        """Retorna True se OPENROUTER_API_KEY e OPENROUTER_MODEL estiverem configurados."""
        return bool(
            self.openrouter_api_key
            and self.openrouter_api_key.get_secret_value().strip()
            and self.openrouter_model
        )

    def validate_llm_configuration(self) -> None:
        """Valida que pelo menos um provedor de LLM possui credenciais configuradas."""
        if not self.has_openai_credentials and not self.has_openrouter_credentials:
            raise ConfigurationError(
                "Nenhum provedor de LLM configurado. Defina OPENAI_API_KEY ou "
                "OPENROUTER_API_KEY + OPENROUTER_MODEL no ambiente ou no arquivo .env."
            )


def get_settings() -> Settings:
    """Carrega e retorna uma instância validada de Settings."""
    return Settings()
