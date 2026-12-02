# CONTEXT.md — Estado Técnico Vivo (`AccountingAgent 0.4`)

> Última atualização: 2026-12-02 (conclusão da Etapa 4 — Testes de integração reais, Experimentos da Aula 1, Operações A/B/C e Relatório do Ciclo 1).

## 1. Arquitetura e Diretórios

- **Workspace:** `/home/ericbueno/Dev/AccountingAgent` (pacote `accounting-agent`, módulo `accounting_agent`).
- **Stack efetiva (`uv.lock`):**
  - Python `3.13.18` (`.python-version = 3.13`, `requires-python = ">=3.12"`)
  - `uv 0.13.6`
  - `langchain-core==1.8.5`, `langchain-openai==1.8.5`, `openai==3.61.0`
  - `pydantic==2.14.4`, `pydantic-settings==2.16.3`, `python-dotenv==1.2.4`
  - `pytest==9.2.0`, `ruff==0.17.6`
- **Cadeia de LLM validada no ambiente:** `openai:gpt-6-luna` → `openai:gpt-5-mini` → `openrouter:google/gemini-2.5-flash-lite`.

## 2. Status dos Componentes

| Componente | Caminho | Status |
| :--- | :--- | :--- |
| Configuração e Settings | `src/accounting_agent/config.py` | Implementado e testado |
| Plano de Contas externo | `data/plano_de_contas.json` | Criado e validado ao vivo |
| Domínio contábil (`Decimal`, validador, repositórios) | `src/accounting_agent/domain/` | Implementado e testado |
| Factory de LLM e fallback | `src/accounting_agent/llm/` | Implementado e testado (unitário + integração real `gpt-6-luna`) |
| Ferramentas (`consultar_plano_de_contas`, `registrar_lancamento`) | `src/accounting_agent/tools/` | Implementado e testado (unitário + ao vivo) |
| Planner (`with_structured_output`) e Prompts | `src/accounting_agent/agents/planner.py`, `prompts.py` | Implementado, refinado após teste ao vivo e testado |
| Agent Loop explícito (`bind_tools`, `max_iterations=8`) | `src/accounting_agent/agents/loop.py` | Implementado e validado nas Operações A, B e C |
| CLI (`accounting-agent`) | `src/accounting_agent/cli.py` | Implementado e validado ao vivo |
| Experimentos da Aula 1 | `scripts/experimentos_aula_1.py`, `docs/experimentos.md` | Executados ao vivo e documentados |
| Evidências Operações A, B e C | `docs/experiments/operacao_{a,b,c}_{log.txt,trace.json}` | Capturadas ao vivo (`openai:gpt-6-luna`) |
| Relatório do Ciclo 1 | `docs/relatorio_ciclo_1/relatorio.md` | Redigido nas 7 seções do gabarito (falta apenas preencher Seção 1 — Identificação) |
| Pacote `skills/` | `src/accounting_agent/skills/__init__.py` | Placeholder reservado para o Ciclo 2 |

## 3. Decisões Técnicas Registradas

- [ADR-0001](adr/0001-stack-python-uv-langchain.md): Stack Python 3.13, `uv`, LangChain 1.x e Pydantic v2.
- [ADR-0002](adr/0002-validacao-decimal-plano-contas.md): Validação determinística com `Decimal` e plano de contas externo.
- [ADR-0003](adr/0003-planner-agent-loop-falhas.md): Planner estruturado e Agent Loop explícito com tratamento de falhas (`max_iterations = 8`).
- [ADR-0004](adr/0004-fallback-openai-openrouter.md): Factory de LLM com fallback OpenAI (`gpt-6-luna` → `gpt-5-mini`) → OpenRouter.

## 4. Testes e Execuções Reais Registrados

- `uv run ruff check .`: **All checks passed!**
- `uv run pytest -q`: **42 passed, 2 deselected** (suite unitária offline).
- `uv run pytest -m integration -v`: **2 passed** (`test_llm_real_suporta_structured_output_e_bind_tools` e `test_operacao_a_end_to_end_live` com `openai:gpt-6-luna`, 0 fallbacks).
- Execuções reais CLI:
  - Operação A (`COMPLETED`, 3 iterações): D `4.1.2` / C `1.1.2` — R$ 2.500,00 (`76cbe265-6ab2-4c60-aaee-02a2b94a8a96`).
  - Operação B (`COMPLETED`, 4 iterações, com adaptação autônoma `"dinheiro"` → `"caixa"`): D `4.1.1` / C `1.1.1` — R$ 480,00 (`3745f26e-4898-4184-8461-9f338f20306b`).
  - Operação C (`COMPLETED`, 3 iterações): D `1.1.2` / C `1.1.3` — R$ 1.200,00 (`59693f87-46e2-49ad-9f7f-b3320e4abf5c`).

## 5. Limitações e Pendências Conhecidas

- Versão `v0.4` concluída, revisada, publicada no GitHub (`https://github.com/ericfloriano/AccountingAgent`) e sincronizada com `ai-memory` via CLI local (`ai-memory 3.2.8`).
- Evoluções previstas para os próximos ciclos do curso: `skills/` (Ciclo 2), memória persistente/RAG (Ciclo 3), multiagentes (Ciclo 4), harness/segurança/avaliação (Ciclo 5) e API/human-in-the-loop/deploy (Ciclo 6).
