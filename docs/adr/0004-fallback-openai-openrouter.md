# ADR-0004: Factory de LLM com Fallback OpenAI → OpenRouter

- **Status:** Aceita
- **Data:** 2026-12-01
- **Contexto:** Chamadas a APIs externas de LLM podem sofrer timeouts, HTTP 429, erros 5xx ou indisponibilidade temporária de modelos específicos (`gpt-6-luna`), comprometendo a execução do agente.

## Decisão

Implementar `LLMFactory` e `FallbackLLMRunner` (`src/accounting_agent/llm/factory.py`) seguindo ordem estrita:
1. OpenAI primário (`OPENAI_PRIMARY_MODEL`, padrão `gpt-6-luna`)
2. OpenAI secundário (`OPENAI_FALLBACK_MODEL`, padrão `gpt-5-mini`)
3. OpenRouter (`OPENROUTER_MODEL` via `OPENROUTER_BASE_URL`, padrão `https://openrouter.ai/api/v1`)

Regras obrigatórias:
- Pular provedores sem credenciais configuradas.
- Preservar `with_structured_output()` e `bind_tools()` em todos os provedores, sem desabilitar recursos silenciosamente.
- Acionar fallback apenas em falhas de infraestrutura/API/modelo indisponível (ou falha de parsing na saída estruturada), **nunca** em erros de validação contábil.
- Em erro de autenticação (`401`) na OpenAI, pular diretamente para o próximo provedor distinto (OpenRouter) em vez de tentar outro modelo com a mesma chave inválida.
- Registrar cada transição em `FallbackEvent` no `ExecutionTrace`.
- Não substituir silenciosamente `gpt-6-luna`; validar disponibilidade real via teste de integração assim que as credenciais forem fornecidas.

## Alternativas Consideradas

1. **Modelo fixo único sem fallback:** descartado por fragilidade operacional e descumprimento da especificação.
2. **Remover `with_structured_output()` para modelos incompatíveis:** descartado porque compromete contratos e viola `AGENTS.md`.

## Consequências

- **Positivas:** resiliência a falhas transitórias e auditoria transparente de qual provedor/modelo atendeu cada chamada.
- **Negativas / Trade-offs:** requer que modelos configurados no OpenRouter suportem tool calling e saída estruturada.
