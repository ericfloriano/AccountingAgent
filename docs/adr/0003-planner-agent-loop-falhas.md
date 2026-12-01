# ADR-0003: Planner Estruturado e Agent Loop Explícito com Tratamento de Falhas

- **Status:** Aceita
- **Data:** 2026-12-01
- **Contexto:** O Desafio do Ciclo 1 avalia as competências **Agent loop** e **Tools**, exigindo planejamento explícito antes da ação, uso de ferramentas via function calling, critério de encerramento, limite de iterações, tratamento de falhas e rastreabilidade completa para auditoria.

## Decisão

1. Separar o fluxo em duas fases explícitas:
   - **Planner (`agents/planner.py`):** gera `PlanoContabil` via `with_structured_output()`, contendo tanto extração semântica quanto lista ordenada `etapas: list[EtapaPlano]`, logado antes de qualquer chamada de ferramenta.
   - **Agent Loop (`agents/loop.py`):** loop explícito (`for iteracao in range(1, max_iterations + 1)`) usando `bind_tools()`, com limite padrão `max_iterations = 8` (configurável via `AGENT_MAX_ITERATIONS`).
2. Controlar o encerramento por estado determinístico: `AgentStatus.COMPLETED` só é atingido quando `registrar_lancamento` tiver confirmado persistência positiva no domínio (bloqueando alucinações textuais de conclusão).
3. Tratar falhas sem travar:
   - Erros estruturados de ferramentas retornam via `ToolMessage` para o agente corrigir argumentos e tentar novamente.
   - Chamadas inválidas idênticas repetidas consecutivamente encerram o loop (`FAILED_REPEATED_ERROR`).
   - Estouro de iterações encerra sem persistência (`FAILED_MAX_ITERATIONS`).
   - Falta de informações essenciais encerra sem inventar dados (`FAILED_MISSING_INFO`).
4. Registrar toda a execução em `ExecutionTrace` (serializável em JSON).

## Alternativas Consideradas

1. **`AgentExecutor` / abstrações opacas:** descartado porque oculta o controle fino do estado, critério determinístico de encerramento e detecção de erro repetido.

## Consequências

- **Positivas:** máxima observabilidade, testabilidade determinística com fakes e evidências limpas para o relatório do Ciclo 1.
- **Negativas / Trade-offs:** maior responsabilidade explícita de manutenção do histórico de mensagens.
