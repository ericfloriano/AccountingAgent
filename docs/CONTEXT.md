# CONTEXT.md — Estado Técnico Vivo (`AccountingAgent 0.4`)

> Última atualização: 2026-12-01 (conclusão das Etapas 2 e 3 — Fundação, Domínio, LLM, Ferramentas, Planner, Agent Loop e CLI).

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
| Factory de LLM e fallback | `src/accounting_agent/llm/factory.py`, `llm/schemas.py` | Implementado e testado (unitário); integração real pendente de `.env` |
| Ferramenta `consultar_plano_de_contas` | `src/accounting_agent/tools/plano_contas.py` | Implementado e testado |
| Ferramenta `registrar_lancamento` | `src/accounting_agent/tools/lancamentos.py` | Implementado e testado |
| Prompts (sem plano de contas) | `src/accounting_agent/agents/prompts.py` | Implementado e testado |
| Planner (`with_structured_output`) | `src/accounting_agent/agents/planner.py` | Implementado e testado |
| Agent Loop explícito (`bind_tools`) | `src/accounting_agent/agents/loop.py` | Implementado e testado |
| CLI (`accounting-agent`) | `src/accounting_agent/cli.py` | Implementado e verificado |
| Script experimentos Aula 1 | `scripts/experimentos_aula_1.py` | Implementado (pronto para execução com `.env`) |
| Pacote `skills/` | `src/accounting_agent/skills/__init__.py` | Placeholder reservado para o Ciclo 2 |
| Testes de integração reais | `tests/integration/test_llm_providers_live.py`, `test_end_to_end_live.py` | Implementados (`@pytest.mark.integration`), pendentes de execução com `.env` |
| Experimentos reais e Relatório Ciclo 1 | `docs/experimentos.md`, `docs/experiments/`, `docs/relatorio_ciclo_1/relatorio.md` | Pendente (Etapa 4 — requer `.env` com credenciais reais) |

## 3. Decisões Técnicas Registradas

- [ADR-0001](adr/0001-stack-python-uv-langchain.md): Stack Python 3.13, `uv`, LangChain 1.x e Pydantic v2.
- [ADR-0002](adr/0002-validacao-decimal-plano-contas.md): Validação determinística com `Decimal` e plano de contas externo.
- [ADR-0003](adr/0003-planner-agent-loop-falhas.md): Planner estruturado e Agent Loop explícito com tratamento de falhas (`max_iterations = 8`).
- [ADR-0004](adr/0004-fallback-openai-openrouter.md): Factory de LLM com fallback OpenAI (`gpt-6-luna` → `gpt-5-mini`) → OpenRouter.

## 4. Testes e Verificações Executados

- `uv run ruff check .`: **All checks passed!**
- `uv run pytest -v`: **42 passed, 2 deselected in 2.08s** (todos os testes unitários offline verdes; os 2 testes marcados com `@pytest.mark.integration` são desmarcados por padrão).
- `uv run accounting-agent --help`: CLI operacional e opções verificadas.

## 5. Limitações e Pendências Conhecidas

- MCP `ai-memory` indisponível nesta sessão; documentação local mantida como fonte de verdade.
- Arquivo `.env` ainda não existe no ambiente local (`OPENAI_API_KEY` e `OPENROUTER_API_KEY` ausentes). A verificação real de `gpt-6-luna` / fallback e os experimentos da Etapa 4 aguardam configuração das credenciais pelo usuário.
- Remote do GitHub ainda não configurado; tag `v0.4` só será criada após conclusão da Etapa 4 e revisão final.
