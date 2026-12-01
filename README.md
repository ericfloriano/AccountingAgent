# AccountingAgent 0.4

Agente contábil em Python desenvolvido no **Ciclo 1 — Planning e Execução** do curso *Engenharia de Agentes em Produção* (I2A2 Brasil).

O agente interpreta solicitações contábeis em linguagem natural, elabora um plano explícito em etapas estruturadas (`Planner`), consulta um plano de contas externo via ferramenta (`consultar_plano_de_contas`), executa um **Agent Loop** explícito, limitado e auditável com function calling (`bind_tools()`) e valida deterministicamente as partidas dobradas com `Decimal` antes de persistir o lançamento (`registrar_lancamento`).

## Princípios Arquiteturais

- **Separação neuro-simbólica:** o LLM raciocina e planeja; o domínio contábil em Python valida deterministicamente (o LLM nunca é autoridade final sobre validade contábil).
- **Plano de contas externo:** mantido em `data/plano_de_contas.json`, nunca inserido diretamente no prompt.
- **Precisão monetária exata:** todos os cálculos contábeis usam `decimal.Decimal` (rejeição explícita de `float`).
- **Fallback auditável:** cadeia OpenAI (`gpt-6-luna` → `gpt-5-mini`) → OpenRouter preservando `with_structured_output()` e `bind_tools()`.

## Requisitos

- Python `>= 3.12` (ambiente configurado em Python `3.13` via `.python-version`)
- [uv](https://docs.astral.sh/uv/)
- Chave de API da OpenAI (`OPENAI_API_KEY`) e/ou OpenRouter (`OPENROUTER_API_KEY`)

## Instalação e Configuração

```bash
# 1. Instalar dependências e ambiente virtual gerenciado pelo uv
uv sync

# 2. Configurar variáveis de ambiente
cp .env.example .env
# Edite .env e preencha OPENAI_API_KEY (e/ou OPENROUTER_API_KEY + OPENROUTER_MODEL)
```

> **Segurança:** o arquivo `.env` está listado no `.gitignore` e nunca deve ser versionado.

## Como Executar

```bash
# Operação A (obrigatória)
uv run accounting-agent "Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária."

# Salvando o trace completo de auditoria em JSON
uv run accounting-agent \
  "Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária." \
  --save-trace docs/experiments/operacao_a_trace.json
```

### Experimentos didáticos da Aula 1 (isolados do agente)

```bash
uv run python scripts/experimentos_aula_1.py
```

## Testes e Qualidade

```bash
# Lint e formatação estática
uv run ruff check .

# Testes unitários (offline, sem exigir chaves de API)
uv run pytest

# Testes de integração com APIs reais (requer .env configurado)
uv run pytest -m integration
```

## Estrutura do Projeto

```text
AccountingAgent/
├── data/plano_de_contas.json        # Plano de contas externo
├── docs/
│   ├── SPEC.md                      # Especificação técnica consolidada
│   ├── CONTEXT.md                   # Estado técnico vivo
│   ├── HANDOFF.md                   # Ponto de continuidade entre sessões
│   ├── experimentos.md              # Experimentos da Aula 1 (Etapa 4)
│   ├── experiments/                 # Evidências brutas e traces JSON
│   ├── relatorio_ciclo_1/           # Relatório final do Desafio do Ciclo 1
│   └── adr/                         # Architecture Decision Records (0000–0004)
├── scripts/experimentos_aula_1.py   # Script isolado dos 3 experimentos da Aula 1
├── src/accounting_agent/
│   ├── config.py                    # Settings tipadas (.env)
│   ├── domain/                      # Modelos, validador Decimal e repositórios
│   ├── llm/                         # Factory e fallback OpenAI/OpenRouter
│   ├── tools/                       # consultar_plano_de_contas e registrar_lancamento
│   ├── agents/                      # Planner, prompts e Agent Loop explícito
│   ├── skills/                      # Reservado para o Ciclo 2
│   └── cli.py                       # Interface de linha de comando
└── tests/
    ├── unit/                        # Testes unitários offline
    └── integration/                 # Testes reais com provedores LLM
```

## Licença

Distribuído sob a licença **MIT**. Veja [LICENSE](LICENSE).
