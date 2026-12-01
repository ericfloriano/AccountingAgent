# ADR-0001: Stack Python 3.13, `uv`, LangChain 1.x e Pydantic v2

- **Status:** Aceita
- **Data:** 2026-12-01
- **Contexto:** O projeto AccountingAgent 0.4 precisa de ambiente reproduzível em Linux, sem Conda, alinhado à stack oficial do curso Engenharia de Agentes em Produção (LangChain, Pydantic, pytest, Ruff) e ao notebook da Aula 1.

## Decisão

Adotar:
- `requires-python = ">=3.12"` no `pyproject.toml`, com ambiente local fixado em **Python 3.13** via `.python-version` (mesma família do notebook da Aula 1).
- Gerenciamento de ambiente virtual e lockfile exclusivamente com `uv` (`uv sync`, `uv run`).
- `langchain-core` e `langchain-openai` (família 1.x) como framework base de modelos, `with_structured_output()` e `bind_tools()`.
- `pydantic` e `pydantic-settings` para schemas de domínio, contratos de ferramentas e configuração.
- `pytest` (com marcador `@pytest.mark.integration` isolado) e `ruff` para testes e qualidade.
- Pacote em layout `src/` (`src/accounting_agent/`) com `hatchling` e entrypoint CLI `accounting-agent`.

## Alternativas Consideradas

1. **LangGraph no Ciclo 1:** descartado nesta versão para manter o Agent Loop 100% explícito, didático e auditável em código Python puro.
2. **Conda / pip puro:** descartado conforme especificação e boas práticas do curso (`uv` garante resolução determinística rápida).

## Consequências

- **Positivas:** ambiente isolado e reprodutível; instalação rápida; alinhamento integral ao material da Aula 1.
- **Negativas / Trade-offs:** exige `uv` instalado na máquina de desenvolvimento.
