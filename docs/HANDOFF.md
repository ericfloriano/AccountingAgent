# HANDOFF.md — Continuidade do Desenvolvimento (`AccountingAgent 0.4`)

> Última atualização: 2026-12-01.

## Etapa Atual

- **Etapa 1 (Alinhamento e planejamento técnico):** Concluída e aprovada.
- **Etapa 2 (Fundação e domínio):** Concluída e commitada.
- **Etapa 3 (LLM, ferramentas, Planner, Agent Loop e CLI):** Concluída e validada com 42 testes unitários + Ruff limpo.
- **Etapa 4 (Experimentos reais com LLM e fechamento do Ciclo 1):** **Próxima etapa** — aguarda apenas a configuração do arquivo `.env` com credenciais reais (`OPENAI_API_KEY` e/ou `OPENROUTER_API_KEY` + `OPENROUTER_MODEL`).

## O que foi Concluído

1. Alinhamento oficial de `DEVELOPMENT_SPEC.md`, criação de `docs/SPEC.md`, `README.md`, `LICENSE` (MIT), `.gitignore`, `.env.example`, `.python-version` (`3.13`), `pyproject.toml`, `data/plano_de_contas.json` e ADRs `0000`–`0004`.
2. Domínio contábil determinístico em `Decimal` (`domain/models.py`, `domain/validator.py`, `domain/repositories.py`) e `config.py`.
3. Factory de LLM com fallback auditável OpenAI (`gpt-6-luna` → `gpt-5-mini`) → OpenRouter (`llm/factory.py`, `llm/schemas.py`), preservando `with_structured_output()` e `bind_tools()`, com sanitização de segredos em logs/eventos.
4. Ferramentas `consultar_plano_de_contas` e `registrar_lancamento` (`tools/`).
5. Planner estruturado (`agents/planner.py`) com `PlanoContabil` + `etapas: list[EtapaPlano]`, prompts sem plano de contas (`agents/prompts.py`) e Agent Loop explícito, limitado (`max_iterations = 8`) e auditável (`agents/loop.py`).
6. CLI `accounting-agent` (`cli.py`) com suporte a `--save-trace` e `--json`, além de `scripts/experimentos_aula_1.py`.
7. Suite completa de 42 testes unitários offline verdes + 2 testes `@pytest.mark.integration` prontos + `ruff check .` sem avisos.

## Próximas Tarefas em Ordem de Prioridade (Etapa 4)

1. Usuário criar `.env` (a partir de `.env.example`) com `OPENAI_API_KEY` e/ou `OPENROUTER_API_KEY` + `OPENROUTER_MODEL`.
2. Executar `uv run pytest -m integration -v` para verificar compatibilidade real de `gpt-6-luna`, `gpt-5-mini` e OpenRouter com `with_structured_output()` e `bind_tools()`.
3. Executar `uv run python scripts/experimentos_aula_1.py` e registrar os 3 experimentos em `docs/experimentos.md`.
4. Executar o agente com LLM real na **Operação A** (obrigatória) e nas **Operações B e C** (opcionais), salvando traces e logs em `docs/experiments/`.
5. Redigir `docs/relatorio_ciclo_1/relatorio.md` seguindo as 7 seções oficiais de `desafio_1.pdf` (incluindo evidências reais).
6. Atualizar `README.md`, `docs/CONTEXT.md` e `docs/HANDOFF.md`, revisar Git e preparar a tag `v0.4`.

## Bloqueios e Pendências

- **Bloqueio para Etapa 4:** `.env` ainda não configurado com chaves de API (não simulamos chamadas reais na execução normal).
- **Memória externa:** MCP `ai-memory` indisponível nesta sessão.
- **GitHub:** informar ou configurar `origin` quando desejar publicar o repositório e preencher a Seção 1 (Identificação) do relatório do Ciclo 1.

## Arquivos Relevantes para Continuar

- `.env.example`, `src/accounting_agent/cli.py`, `scripts/experimentos_aula_1.py`
- `tests/integration/test_llm_providers_live.py`, `tests/integration/test_end_to_end_live.py`
- `docs/SPEC.md`, `docs/CONTEXT.md`, `docs/adr/`
