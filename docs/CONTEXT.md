# CONTEXT.md — Estado Técnico Vivo (`AccountingAgent 0.4`)

> Última atualização: 2026-12-01 (conclusão da Etapa 2 — Fundação e Domínio).

## 1. Arquitetura e Diretórios

- **Workspace:** `/home/ericbueno/Dev/AccountingAgent` (pacote `accounting-agent`, módulo `accounting_agent`).
- **Stack efetiva (`uv.lock`):**
  - Python `3.13.18` (`.python-version = 3.13`, `requires-python = ">=3.12"`)
  - `uv 0.13.6`
  - `langchain-core==1.8.5`, `langchain-openai==1.8.5`, `openai==3.61.0`
  - `pydantic==2.14.4`, `pydantic-settings==2.16.3`, `python-dotenv==1.2.4`
  - `pytest==9.2.0`, `ruff==0.17.6`

## 2. Status dos Componentes

| Componente | Caminho | Status |
| :--- | :--- | :--- |
| Configuração e Settings | `src/accounting_agent/config.py` | Implementado e testado |
| Plano de Contas externo | `data/plano_de_contas.json` | Criado (grafia oficial de `desafio_1.pdf`) |
| Modelos de domínio (`Decimal`) | `src/accounting_agent/domain/models.py` | Implementado e testado |
| Validador determinístico | `src/accounting_agent/domain/validator.py` | Implementado e testado |
| Repositórios (JSON / JSONL) | `src/accounting_agent/domain/repositories.py` | Implementado e testado |
| Pacote `skills/` | `src/accounting_agent/skills/__init__.py` | Placeholder reservado para o Ciclo 2 |
| Factory de LLM e fallback | `src/accounting_agent/llm/` | Em andamento (Etapa 3) |
| Ferramentas (`consultar_plano_de_contas`, `registrar_lancamento`) | `src/accounting_agent/tools/` | Em andamento (Etapa 3) |
| Planner e Agent Loop | `src/accounting_agent/agents/` | Em andamento (Etapa 3) |
| CLI e script Aula 1 | `src/accounting_agent/cli.py`, `scripts/experimentos_aula_1.py` | Em andamento (Etapa 3) |
| Experimentos reais e Relatório Ciclo 1 | `docs/experimentos.md`, `docs/relatorio_ciclo_1/` | Pendente (Etapa 4 — aguarda `.env`) |

## 3. Decisões Técnicas Registradas

- [ADR-0001](adr/0001-stack-python-uv-langchain.md): Stack Python 3.13, `uv`, LangChain 1.x e Pydantic v2.
- [ADR-0002](adr/0002-validacao-decimal-plano-contas.md): Validação determinística com `Decimal` e plano de contas externo.
- [ADR-0003](adr/0003-planner-agent-loop-falhas.md): Planner estruturado e Agent Loop explícito com tratamento de falhas.
- [ADR-0004](adr/0004-fallback-openai-openrouter.md): Factory de LLM com fallback OpenAI (`gpt-6-luna` → `gpt-5-mini`) → OpenRouter.

## 4. Testes Executados

- `uv run ruff check .`: **All checks passed!**
- `uv run pytest -v`: **23 passed in 0.13s** (testes unitários de `config`, `domain/models`, `domain/validator` e `domain/repositories`).

## 5. Limitações e Pendências Conhecidas

- MCP `ai-memory` indisponível nesta sessão; documentação local mantida como fonte de verdade.
- Variáveis `.env` (`OPENAI_API_KEY`, `OPENROUTER_API_KEY`) ainda não configuradas; testes de integração reais (`gpt-6-luna` e fallback) pendentes.
