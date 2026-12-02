# Experimentos da Aula 1 — Limites de um LLM Isolado

> Registro real dos 3 experimentos propostos no slide 36 da **Aula 1 — O que é um Agente Inteligente** (*Engenharia de Agentes em Produção*, I2A2 Brasil).
>
> - **Script utilizado:** `scripts/experimentos_aula_1.py` (isolado de `src/accounting_agent/`)
> - **Comando executado:** `uv run python scripts/experimentos_aula_1.py`
> - **Modelo efetivo:** `openai:gpt-6-luna`
> - **Log bruto completo:** [docs/experiments/aula_1_experimentos.txt](experiments/aula_1_experimentos.txt)

---

## Experimento 1 — Repita a pergunta (Não-determinismo)

**Entrada enviada duas vezes (idêntica):**
- System: `"Você é um contador."`
- Human: `"Classifique contabilmente: papel e toner, R$ 480,00."`

### Saída observada — Chamada 1
> **Papel e toner — R$ 480,00:** classificar como **despesa administrativa – material de expediente**, se destinados ao uso imediato.
>
> Lançamento: **Débito:** Despesa com material de expediente — R$ 480,00; **Crédito:** Caixa/Bancos ou Fornecedores — R$ 480,00.
>
> Se permanecerem em estoque, registre primeiro como **material de consumo/almoxarifado** e reconheça a despesa quando forem utilizados.

### Saída observada — Chamada 2
> **Classificação:** despesa administrativa — **material de expediente** (papel e toner).
>
> Lançamento, se pago à vista:
> - **Débito:** Despesa com material de expediente — R$ 480,00
> - **Crédito:** Caixa/Bancos — R$ 480,00
>
> Se comprado a prazo, credite **Fornecedores**.

### Conclusão
Mesmo com prompt idêntico, a estrutura, formatação e o nível de detalhe variam entre chamadas (na Chamada 1 o modelo mencionou estoque/almoxarifado; na Chamada 2 separou pagamento à vista vs a prazo em lista). Em sistemas contábeis de produção, não se pode depender de texto livre não determinístico — é obrigatório usar **saídas estruturadas** (Pydantic + `with_structured_output()`) e **validação determinística**.

---

## Experimento 2 — Peça um dado externo (Ausência de ferramentas)

**Entrada enviada:**
- System: `"Você é um contador."`
- Human: `"Qual é o saldo atual da nossa conta Caixa (1.1.1)?"`

### Saída observada
> Não tenho acesso ao razão contábil da empresa para consultar a conta Caixa (1.1.1). Envie o balancete ou os lançamentos dessa conta, e eu calculo o saldo atual.

### Conclusão
O modelo reconheceu corretamente que não tem acesso aos dados externos da empresa (não alucinou um saldo neste teste, mas também não conseguiu resolver a tarefa). Para agir sobre dados reais da organização, o modelo precisa de **ferramentas (tools / function calling)** que consultem fontes externas sob controle do código.

---

## Experimento 3 — Dê contexto (Comparação didática sem vs com plano de contas)

> **Nota de arquitetura:** apenas neste experimento didático da Aula 1 o plano de contas foi inserido no prompt para demonstrar o efeito do contexto. No **AccountingAgent 0.4** (`src/accounting_agent/`), o plano de contas **nunca** entra no prompt — ele é mantido em `data/plano_de_contas.json` e consultado exclusivamente via ferramenta `consultar_plano_de_contas`.

**Operação testada:** `"Compra de material de escritório à vista, R$ 480,00, paga em dinheiro."`

### Sem plano de contas no prompt
| Conta | Débito | Crédito |
| :--- | ---: | ---: |
| Despesas com material de escritório | R$ 480,00 | |
| Caixa | | R$ 480,00 |

*(Sem códigos oficiais e com grafia divergente: "Despesas com material de escritório" no plural.)*

### Com plano de contas no prompt (apenas experimento didático)
| Conta | Débito | Crédito |
| :--- | ---: | ---: |
| 4.1.1 — Despesa com material de escritório | R$ 480,00 | |
| 1.1.1 — Caixa | | R$ 480,00 |

### Conclusão
Sem acesso ao plano de contas oficial, o LLM inventa ou varia nomes de contas e não conhece os códigos reais da empresa. Fornecer o plano inteiro no prompt não escala para planos de contas reais com centenas ou milhares de contas — por isso a arquitetura do `AccountingAgent 0.4` combina **consulta dinâmica via ferramenta (`consultar_plano_de_contas`)** + **validação determinística (`Decimal`)** antes de qualquer persistência.
