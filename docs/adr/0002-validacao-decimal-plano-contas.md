# ADR-0002: Validação Contábil Determinística com `Decimal` e Plano de Contas Externo

- **Status:** Aceita
- **Data:** 2026-12-01
- **Contexto:** Lançamentos contábeis exigem exatidão monetária absoluta e aderência estrita a um plano de contas oficial. LLMs são probabilísticos, podem alucinar códigos de conta e aritmética de ponto flutuante (`float`) introduz erros de precisão.

## Decisão

1. Manter o plano de contas exclusivamente em arquivo externo (`data/plano_de_contas.json`), adotando os nomes oficiais de `desafio_1.pdf`, e **nunca** inseri-lo no prompt do LLM.
2. O acesso do agente ao plano de contas ocorre unicamente via ferramenta `consultar_plano_de_contas`.
3. No domínio (`domain/models.py` e `domain/validator.py`), representar todos os valores monetários com `decimal.Decimal` e **rejeitar explicitamente `float` e `bool`**.
4. Na fronteira de tool calling (`registrar_lancamento`), receber valores monetários como `str` decimal (ex.: `"2500.00"`) para compatibilidade com JSON Schema e conversão segura `str -> Decimal` sem passagem por `float`.
5. Validar deterministicamente: existência de contas, valores finitos `> 0` com até 2 casas decimais, presença de débito e crédito, igualdade exata `sum(debitos) == sum(creditos)`, histórico e justificativa não vazios e proibição de anulação (mesma conta debitada e creditada no mesmo lançamento).
6. Persistir lançamentos em `data/lancamentos.jsonl` (configurável por `LEDGER_PATH`, ignorado no Git) **somente** após `ResultadoValidacao.valido is True`.

## Alternativas Consideradas

1. **Pedir ao LLM para conferir se débito == crédito:** descartado; viola o princípio central do curso e não oferece garantia determinística.
2. **Usar `float` com tolerância (`abs(d - c) < 1e-6`):** descartado; inadequado para domínio contábil.

## Consequências

- **Positivas:** garantia matemática de partidas dobradas; impossibilidade de persistir contas inexistentes; erros estruturados permitem autocorreção no Agent Loop.
- **Negativas / Trade-offs:** exige conversão cuidadosa na borda JSON/tool calling.
