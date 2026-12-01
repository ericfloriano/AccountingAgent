# Especificação Técnica Consolidada — AccountingAgent 0.4

> Consolidada e aprovada ao final da **Etapa 1**, incorporando os documentos oficiais do curso (`Aula 1 — O que é um Agente Inteligente.pdf`, `desafio_1.pdf`, `Curso de Engenharia de Agentes - Exemplo 1.ipynb`) e as decisões técnicas aprovadas pelo autor do projeto.

## 1. Escopo e Objetivos

Construir o primeiro workflow agentic completo do **AccountingAgent (v0.4)** capaz de:

1. Receber operações contábeis em linguagem natural via CLI.
2. Elaborar um **plano explícito estruturado** (`PlanoContabil` com lista ordenada `etapas: list[EtapaPlano]`) via `with_structured_output()` e registrá-lo antes de agir.
3. Consultar o plano de contas externo (`data/plano_de_contas.json`) exclusivamente por meio da ferramenta `consultar_plano_de_contas`.
4. Executar um **Agent Loop explícito, limitado e auditável** (`max_iterations = 8`, configurável por `AGENT_MAX_ITERATIONS`) usando `bind_tools()`.
5. Validar deterministicamente as partidas dobradas com `Decimal` (sem `float`) antes de qualquer persistência em `data/lancamentos.jsonl` (configurável por `LEDGER_PATH`).
6. Recuperar de falhas de ferramentas ou encerrar de forma controlada e rastreável.
7. Operar com factory de LLM e fallback auditável: OpenAI (`gpt-6-luna` → `gpt-5-mini`) → OpenRouter.

## 2. Alinhamentos Oficiais da Etapa 1

| Ponto | Decisão oficial adotada |
| :--- | :--- |
| Diretório e pacote | Workspace `/home/ericbueno/Dev/AccountingAgent`; pacote `accounting-agent`; módulo `accounting_agent`. |
| Versão Python | `requires-python = ">=3.12"`, ambiente local fixado em `3.13` (`.python-version`) via `uv`. |
| Nomes do Plano de Contas | Grafia oficial de `desafio_1.pdf`: `1.1.3 Clientes (duplicatas a receber)`, `4.1.1 Despesa com material de escritório`, `4.1.2 Despesa com aluguel`. |
| Persistência de lançamentos | `data/lancamentos.jsonl` (configurável por `LEDGER_PATH`), listado no `.gitignore`. |
| Limite do Agent Loop | `max_iterations = 8` (configurável por `AGENT_MAX_ITERATIONS`). |
| Materiais locais `aula_1/` | Mantidos localmente e listados no `.gitignore` para não subir binários ao repositório público MIT. |
| Experimentos da Aula 1 | Isolados em `scripts/experimentos_aula_1.py` e documentados em `docs/experimentos.md`. |
| Pacote `skills/` | Mantido como placeholder (`__init__.py`) para preservar a estrutura da Aula 1; implementação reservada ao Ciclo 2. |

## 3. Regras Contábeis Determinísticas

Implementadas em `src/accounting_agent/domain/validator.py`, independentes do LLM:

1. Valores monetários estritamente em `Decimal` (proibido `float` ou `bool`).
2. Todos os valores devem ser finitos, estritamente positivos (`> Decimal("0")`) e com escala máxima de 2 casas decimais.
3. Todas as contas informadas devem existir em `data/plano_de_contas.json`.
4. O lançamento deve conter pelo menos uma partida de débito e uma partida de crédito.
5. Igualdade exata: `sum(debitos) == sum(creditos)`.
6. `historico` e `justificativa` são obrigatórios e não podem ser vazios ou triviais (mínimo 5 caracteres úteis).
7. Rejeição de anulação sem sentido: a mesma conta não pode aparecer simultaneamente a débito e a crédito no mesmo lançamento (`SAME_ACCOUNT_DEBIT_AND_CREDIT`).
8. Nenhuma persistência ocorre se `ResultadoValidacao.valido` for `False`.

## 4. Contratos Principais

- **Planner:** `PlanoContabil` (`operacao_identificada`, `valor_identificado`, `meio_pagamento_ou_recebimento`, `intencao_contabil`, `informacoes_ausentes`, `etapas: list[EtapaPlano]`).
- **Ferramenta 1:** `consultar_plano_de_contas(termo, grupo, codigo, listar_todas)`.
- **Ferramenta 2:** `registrar_lancamento(partidas, historico, justificativa)` com `valor: str` na fronteira de tool calling convertido deterministicamente para `Decimal`.
- **Auditoria:** `ExecutionTrace` registrando plano, provedor/modelo, eventos de fallback, iterações, chamadas e resultados de ferramentas, erros recuperados, validação final, lançamento persistido e status final (`AgentStatus`).

## 5. Critérios de Aceite da v0.4

Consulte a seção 17 de `DEVELOPMENT_SPEC.md` e o roteiro de 7 seções de `desafio_1.pdf` para o relatório final em `docs/relatorio_ciclo_1/relatorio.md`.
