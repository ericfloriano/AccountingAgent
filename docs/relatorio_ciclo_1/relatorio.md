# Relatório do Desafio do Ciclo 1 — Planning e Execução (`AccountingAgent 0.4`)

---

## 1. Identificação

- **Nome:** Eric Floriano da Silveira Bueno
- **E-mail de inscrição:** ericfloriano@gmail.com
- **Link do repositório no GitHub:** [https://github.com/ericfloriano/AccountingAgent](https://github.com/ericfloriano/AccountingAgent)
- **Versão / Tag entregue:** `v0.4` (branch `main`)

---

## 2. Operação Resolvida

Foram executadas e validadas com LLM real (`openai:gpt-6-luna`) a **Operação A (obrigatória)** e as **Operações B e C (opcionais)** para comprovar a generalização do fluxo.

| Operação | Entrada em texto livre | Resultado contábil esperado |
| :--- | :--- | :--- |
| **A (obrigatória)** | `"Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária."` | **D:** `4.1.2` Despesa com aluguel (R$ 2.500,00) / **C:** `1.1.2` Bancos conta movimento (R$ 2.500,00) |
| **B (opcional)** | `"Compra de material de escritório à vista, no valor de R$ 480,00, paga em dinheiro."` | **D:** `4.1.1` Despesa com material de escritório (R$ 480,00) / **C:** `1.1.1` Caixa (R$ 480,00) |
| **C (opcional)** | `"Recebimento de R$ 1.200,00 de um cliente, referente a uma duplicata, depositado na conta bancária."` | **D:** `1.1.2` Bancos conta movimento (R$ 1.200,00) / **C:** `1.1.3` Clientes (duplicatas a receber) (R$ 1.200,00) |

---

## 3. O Plano do Agente

### Como o plano é gerado
O módulo `AccountingPlanner` (`src/accounting_agent/agents/planner.py`) recebe a solicitação em linguagem natural e chama o LLM utilizando **`with_structured_output(PlanoContabil)`** (Pydantic v2), sem nenhum acesso ao plano de contas no prompt.

O schema `PlanoContabil` estrutura:
- `operacao_identificada`, `valor_identificado`, `meio_pagamento_ou_recebimento`, `intencao_contabil`, `informacoes_ausentes`;
- `etapas: list[EtapaPlano]` — lista ordenada com `ordem`, `acao`, `ferramenta_sugerida` e `objetivo`.

O plano completo é registrado no `ExecutionTrace` e impresso no log **antes** do início do Agent Loop.

### Etapas planejadas na Operação A (execução real)
1. **`[consultar_plano_de_contas]`** Consultar o plano de contas para identificar as contas correspondentes à despesa de aluguel do escritório e à conta bancária *(objetivo: identificar as contas contábeis adequadas sem presumir códigos).*
2. **`[registrar_lancamento]`** Validar e registrar o lançamento em partidas dobradas: débito na despesa de aluguel e crédito na conta bancária, no valor de R$ 2.500,00, referente a novembro de 2026 *(objetivo: registrar o pagamento do aluguel com débitos e créditos balanceados).*

### Motivo da ordem
Consultar o plano de contas **antes** de registrar impede alucinação de códigos e garante que o agente use exatamente as contas existentes no arquivo externo `data/plano_de_contas.json`.

### O que acontece se uma etapa falha
- **Falha de busca (0 resultados):** a ferramenta devolve orientação explícita para tentar outro termo ou `listar_todas=True`, e o agente ajusta a consulta na iteração seguinte (comprovado ao vivo na **Operação B**, onde `"dinheiro"` retornou 0 resultados e o agente automaticamente buscou `"caixa"`).
- **Falha de validação determinística:** `registrar_lancamento` **não persiste nada** e devolve erros estruturados (`codigo`, `campo`, `mensagem`) via `ToolMessage`, permitindo que o agente corrija os argumentos na próxima iteração.
- **Erro repetido sem correção:** se a mesma chamada inválida se repetir 2 vezes seguidas, o loop interrompe com `AgentStatus.FAILED_REPEATED_ERROR`.
- **Falha de infraestrutura/API de LLM:** o `FallbackLLMRunner` aciona fallback automático `openai:gpt-6-luna` → `openai:gpt-5-mini` → `openrouter:google/gemini-2.5-flash-lite` e registra cada `FallbackEvent`.

---

## 4. Execução

### Ferramentas criadas (function calling via `bind_tools()`)

1. **`consultar_plano_de_contas`** (`src/accounting_agent/tools/plano_contas.py`)
   - **Entrada:** `termo: str | None`, `grupo: str | None`, `codigo: str | None`, `listar_todas: bool = False`.
   - **Saída (JSON estruturado):** `sucesso`, `total`, `contas: [{codigo, nome, grupo}]`, `erro_codigo`, `mensagem`.
   - **Fonte de dados:** leitura exclusiva do arquivo externo `data/plano_de_contas.json` (com busca normalizada sem acentos e tratamento de erro de arquivo/JSON).

2. **`registrar_lancamento`** (`src/accounting_agent/tools/lancamentos.py`)
   - **Entrada:** `partidas: [{codigo_conta, tipo ("debito"|"credito"), valor (str decimal)}]`, `historico: str`, `justificativa: str`.
   - **Saída (JSON estruturado):** `sucesso`, `status` (`"registrado"` | `"rejeitado_validacao"` | `"erro_interno"`), `lancamento_id`, `timestamp_utc`, `partidas`, `total_debitos`, `total_creditos`, `erros`, `mensagem`.
   - **Persistência:** `data/lancamentos.jsonl` (append-only, executada **somente** após validação determinística positiva).

### Funcionamento do Agent Loop, critério de encerramento e limite de iterações
Implementado explicitamente em `src/accounting_agent/agents/loop.py` (`AccountingAgent.executar`):
- **Limite máximo de iterações:** `max_iterations = 8` (configurável por `AGENT_MAX_ITERATIONS`).
- **Ciclo:** a cada iteração, invoca `llm_runner.invoke_with_tools(messages, tools)`, registra a `AIMessage`, executa cada `tool_call` com medição de latência (`duracao_ms`) e anexa `ToolMessage` ao histórico.
- **Critério determinístico de encerramento:** o status só se torna `AgentStatus.COMPLETED` quando o código confirma que `registrar_lancamento` retornou `status == "registrado"` **e** o modelo produz a resposta final sem novas `tool_calls`. Se o LLM tentar declarar conclusão sem ter persistido via ferramenta, o loop bloqueia a alucinação e solicita ação (ou encerra com `FAILED_INCOMPLETE`). Se atingir `max_iterations`, encerra com `FAILED_MAX_ITERATIONS` sem persistir dados.

---

## 5. Resultado

### Operação A (obrigatória) — `COMPLETED` em 3 iterações (`openai:gpt-6-luna`, 0 fallbacks)
- **ID do lançamento:** `76cbe265-6ab2-4c60-aaee-02a2b94a8a96`
- **Débito:** `4.1.2` — Despesa com aluguel — **R$ 2.500,00**
- **Crédito:** `1.1.2` — Bancos conta movimento — **R$ 2.500,00**
- **Histórico:** *"Pagamento do aluguel do escritório referente a novembro de 2026, por transferência bancária."*
- **Justificativa:** *"A despesa de aluguel é debitada e a conta bancária é creditada pela saída de recursos."*

### Operação B (opcional) — `COMPLETED` em 4 iterações (`openai:gpt-6-luna`, 0 fallbacks)
- **ID do lançamento:** `3745f26e-4898-4184-8461-9f338f20306b`
- **Débito:** `4.1.1` — Despesa com material de escritório — **R$ 480,00**
- **Crédito:** `1.1.1` — Caixa — **R$ 480,00**
- **Histórico:** *"Compra de material de escritório à vista, paga em dinheiro."*
- **Justificativa:** *"Debita-se a despesa de material de escritório e credita-se Caixa pela saída do dinheiro."*
- **Destaque de adaptação no loop:** na Iteração 1 o agente buscou `"dinheiro"` (0 resultados); na Iteração 2 ajustou autonomamente para `"caixa"` e encontrou `1.1.1`.

### Operação C (opcional) — `COMPLETED` em 3 iterações (`openai:gpt-6-luna`, 0 fallbacks)
- **ID do lançamento:** `59693f87-46e2-49ad-9f7f-b3320e4abf5c`
- **Débito:** `1.1.2` — Bancos conta movimento — **R$ 1.200,00**
- **Crédito:** `1.1.3` — Clientes (duplicatas a receber) — **R$ 1.200,00**
- **Histórico:** *"Recebimento de R$ 1.200,00 de cliente referente a duplicata, depositado na conta bancária."*
- **Justificativa:** *"O depósito aumenta Bancos conta movimento; a baixa da duplicata reduz Clientes (duplicatas a receber)."*

### Como foi validado (código determinístico)
Todos os lançamentos passaram por `validar_lancamento()` (`src/accounting_agent/domain/validator.py`) utilizando `decimal.Decimal` (com rejeição explícita de `float` e `bool`):
1. Existência de todas as contas em `data/plano_de_contas.json`.
2. Valores finitos, estritamente positivos (`> 0`) e com no máximo 2 casas decimais.
3. Presença obrigatória de pelo menos um débito e um crédito.
4. Igualdade exata `total_debitos == total_creditos` em `Decimal`.
5. Histórico e justificativa obrigatórios e não triviais.
6. Rejeição de anulação sem sentido (mesma conta debitada e creditada).

---

## 6. Evidências de Execução

### Arquivos de evidência anexados no repositório
- Operação A: [operacao_a_log.txt](../experiments/operacao_a_log.txt) | [operacao_a_trace.json](../experiments/operacao_a_trace.json)
- Operação B: [operacao_b_log.txt](../experiments/operacao_b_log.txt) | [operacao_b_trace.json](../experiments/operacao_b_trace.json)
- Operação C: [operacao_c_log.txt](../experiments/operacao_c_log.txt) | [operacao_c_trace.json](../experiments/operacao_c_trace.json)
- Experimentos da Aula 1: [docs/experimentos.md](../experimentos.md) | [aula_1_experimentos.txt](../experiments/aula_1_experimentos.txt)

### Saída completa da Operação A (obrigatória)

```text
[INÍCIO] Run a0634749-ff3a-4c76-87a2-56795ec6f2ae | Solicitação: Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária.

[PLANO GERADO] Modelo: openai:gpt-6-luna
  Operação: Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária.
  Valor identificado: 2500.00
  Meio pagamento/recebimento: Transferência bancária
  Intenção contábil: Reconhecer a despesa de aluguel do escritório contra a conta bancária utilizada no pagamento.
  Etapas planejadas:
    1. [consultar_plano_de_contas] Consultar o plano de contas para identificar as contas correspondentes à despesa de aluguel do escritório e à conta bancária. (objetivo: Identificar as contas contábeis adequadas sem presumir códigos.)
    2. [registrar_lancamento] Validar e registrar o lançamento em partidas dobradas: débito na despesa de aluguel e crédito na conta bancária, no valor de R$ 2.500,00, referente a novembro de 2026. (objetivo: Registrar o pagamento do aluguel com débitos e créditos balanceados.)

[ITERAÇÃO 1/8] Chamando LLM...
  Modelo: openai:gpt-6-luna | tool_calls=2
  [TOOL] consultar_plano_de_contas({"termo": "aluguel", "grupo": "Despesa", "codigo": null, "listar_todas": false})
  [RESULTADO consultar_plano_de_contas] sucesso=True (1ms) -> 1 conta(s) encontrada(s).
  [TOOL] consultar_plano_de_contas({"termo": "bancos", "grupo": "Ativo", "codigo": null, "listar_todas": false})
  [RESULTADO consultar_plano_de_contas] sucesso=True (0ms) -> 1 conta(s) encontrada(s).

[ITERAÇÃO 2/8] Chamando LLM...
  Modelo: openai:gpt-6-luna | tool_calls=1
  [TOOL] registrar_lancamento({"partidas": [{"codigo_conta": "4.1.2", "tipo": "debito", "valor": "2500.00"}, {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "2500.00"}], "historico": "Pagamento do aluguel do escritório referente a novembro de 2026, por transferência bancária.", "justificativa": "A despesa de aluguel é debitada e a conta bancária é creditada pela saída de recursos."})
  [RESULTADO registrar_lancamento] sucesso=True (1ms) -> Lançamento contábil validado e registrado com sucesso.

[ITERAÇÃO 3/8] Chamando LLM...
  Modelo: openai:gpt-6-luna | tool_calls=0
[CONCLUÍDO] Lançamento validado e registrado com sucesso.

========================================================================
STATUS FINAL: completed
Iterações: 3/8 | Ferramentas chamadas: 3 | Fallbacks: 0
Lançamento ID: 76cbe265-6ab2-4c60-aaee-02a2b94a8a96
Partidas registradas:
  - DEBITO  | 4.1.2 Despesa com aluguel | R$ 2500.00
  - CREDITO | 1.1.2 Bancos conta movimento | R$ 2500.00
Totais: Débitos R$ 2500.00 == Créditos R$ 2500.00
Histórico: Pagamento do aluguel do escritório referente a novembro de 2026, por transferência bancária.
Justificativa: A despesa de aluguel é debitada e a conta bancária é creditada pela saída de recursos.
========================================================================
```

---

## 7. O que Resolvi e o que Não Resolvi

### O que funciona e foi comprovado
- Planejamento estruturado explícito via `with_structured_output(PlanoContabil)` antes da execução, sem vazamento do plano de contas no prompt.
- Consulta dinâmica ao plano de contas externo (`consultar_plano_de_contas`) e validação determinística com `Decimal` (`registrar_lancamento`), impedindo qualquer persistência inválida.
- Agent Loop explícito com `bind_tools()`, limite de 8 iterações, recuperação de erros (demonstrada em testes unitários e na adaptação autônoma da Operação B) e rastreabilidade completa (`ExecutionTrace`).
- Execução real validada com `openai:gpt-6-luna` nas Operações A, B e C, além dos 3 experimentos da Aula 1.
- Factory de LLM com fallback OpenAI (`gpt-6-luna` → `gpt-5-mini`) → OpenRouter (`google/gemini-2.5-flash-lite`), coberta por testes unitários.
- 42 testes unitários offline + 2 testes de integração reais verdes, e `ruff check .` sem alertas.

### Aprendizado real durante a validação ao vivo
Na primeira execução do teste de integração da Operação A, o `gpt-6-luna` encontrou corretamente `4.1.2` e `1.1.2`, mas interrompeu com `FAILED_MISSING_INFO` solicitando a *"data efetiva do pagamento"*, embora a ferramenta `registrar_lancamento` gere `timestamp_utc` automaticamente. O refinamento dos prompts em `src/accounting_agent/agents/prompts.py` (esclarecendo quais campos são de fato obrigatórios para partidas dobradas) resolveu o comportamento imediatamente, sem relaxar nenhuma validação determinística.

### Limitações e o que faria diferente nos próximos ciclos
- **Fallback em produção:** a cadeia de fallback foi testada exaustivamente em testes unitários com falhas simuladas (401, 404, 429, parsing error); como `openai:gpt-6-luna` respondeu normalmente em todas as execuções reais, o fallback para `gpt-5-mini` e `openrouter:google/gemini-2.5-flash-lite` não precisou ser acionado durante as operações A, B e C.
- **Persistência atual:** utiliza arquivo JSONL local (`data/lancamentos.jsonl`), adequado ao Ciclo 1; em ciclos futuros evoluirá para banco relacional/auditoria com controle de concorrência, aprovação humana (human-in-the-loop) e leitura de documentos fiscais reais.
- **Memória de projeto (`ai-memory`):** sincronizada via CLI `ai-memory 3.2.8` local (complementando `docs/CONTEXT.md`, `docs/HANDOFF.md` e `docs/adr/`).

