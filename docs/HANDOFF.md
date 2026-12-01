# HANDOFF.md — Continuidade do Desenvolvimento (`AccountingAgent 0.4`)

> Última atualização: 2026-12-01.

## Etapa Atual

- **Etapa 1 (Alinhamento e planejamento técnico):** Concluída e aprovada.
- **Etapa 2 (Fundação e domínio):** Concluída e validada (`ruff` + 23 testes unitários verdes).
- **Etapa 3 (LLM, ferramentas, agente e CLI):** Próxima / iniciando agora.
- **Etapa 4 (Experimentos reais e fechamento do Ciclo 1):** Pendente (depende de `.env` com credenciais reais de LLM).

## O que foi Concluído

- Alinhamento de `DEVELOPMENT_SPEC.md` e criação de `docs/SPEC.md` com as decisões oficiais da Etapa 1.
- Inicialização do repositório Git na branch `main` com `.gitignore` (ignorando `.env`, `.venv`, `aula_1/`, `data/lancamentos.jsonl`), `LICENSE` (MIT), `.env.example`, `.python-version` (`3.13`) e `pyproject.toml`.
- Sincronização do ambiente com `uv sync` (CPython `3.13.18`).
- Criação de `data/plano_de_contas.json` (7 contas com grafia oficial de `desafio_1.pdf`) e ADRs `0000`–`0004`.
- Implementação e testes unitários de `config.py`, `domain/models.py`, `domain/validator.py` e `domain/repositories.py`.

## Próximas Tarefas em Ordem de Prioridade

1. Implementar `llm/schemas.py` e `llm/factory.py` (OpenAI `gpt-6-luna` → `gpt-5-mini` → OpenRouter).
2. Implementar `tools/schemas.py`, `tools/plano_contas.py` e `tools/lancamentos.py`.
3. Implementar `agents/schemas.py`, `agents/prompts.py`, `agents/planner.py` e `agents/loop.py`.
4. Implementar `cli.py` e `scripts/experimentos_aula_1.py`.
5. Escrever e executar testes unitários da Etapa 3 + estruturar testes `@pytest.mark.integration`.
6. Atualizar documentação (`CONTEXT.md`, `HANDOFF.md`, `README.md`) e commitar Etapa 3.

## Bloqueios e Decisões Pendentes

- Sem credenciais de API (`.env`) para executar testes de integração e experimentos reais da Etapa 4.
- MCP `ai-memory` indisponível nesta sessão.

## Arquivos Relevantes

- `docs/SPEC.md`, `docs/CONTEXT.md`, `docs/adr/0001..0004`
- `src/accounting_agent/config.py`, `src/accounting_agent/domain/`
- `data/plano_de_contas.json`
