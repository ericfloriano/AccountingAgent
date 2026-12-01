# AccountingAgent 0.4 --- Especificação Técnica e Plano de Desenvolvimento

## 1. Visão geral

O **AccountingAgent 0.4** é um agente contábil desenvolvido em Python
para interpretar solicitações em linguagem natural, planejar lançamentos
contábeis, consultar um plano de contas externo, executar ferramentas e
validar deterministicamente os lançamentos antes da persistência.

Este projeto é o primeiro workflow agentic completo do curso
**Engenharia de Agentes em Produção**, no Ciclo 1 --- Planning e
Execução.

### Objetivos da versão

-   Implementar um fluxo completo de planejamento e execução agentic.
-   Separar raciocínio/planejamento do LLM das regras contábeis
    determinísticas.
-   Utilizar schemas Pydantic para estruturar planos e lançamentos.
-   Consultar o plano de contas por ferramenta, sem inseri-lo no prompt
    do modelo.
-   Implementar um Agent Loop explícito, limitado e auditável.
-   Implementar fallback entre provedores/modelos de LLM.
-   Registrar evidências, testes, decisões e estado do desenvolvimento.

## 2. Princípios e restrições obrigatórias

1.  **Não codificar antes da aprovação da Etapa 1.** A primeira etapa
    deve produzir alinhamento, decisões, arquitetura, schemas,
    assinaturas das ferramentas e plano de execução. Apresente os
    resultados para aprovação explícita.
2.  O plano de contas deve permanecer em arquivo externo e ser acessado
    por ferramenta. Nunca copie o plano inteiro para o prompt do LLM.
3.  Valores monetários devem usar `Decimal`; não utilizar `float` em
    cálculos contábeis.
4.  A validação de partidas dobradas deve ser determinística e
    independente do LLM.
5.  Nenhum lançamento pode ser persistido antes de passar por todas as
    validações.
6.  Não simular respostas de provedores ou ferramentas em execução real.
    Mocks e fakes são permitidos somente nos testes.
7.  Não declarar testes aprovados sem executá-los.
8.  Não inventar funcionalidades, evidências, resultados de testes ou
    capacidades do equipamento/sistema.
9.  Preservar decisões já aprovadas. Qualquer mudança de escopo ou
    arquitetura deve ser justificada e submetida à aprovação.
10. Registrar decisões, progresso e pendências na documentação e na
    memória de projeto.

## 3. Ambiente e stack

-   Sistema de desenvolvimento: Linux.
-   Diretório do projeto: `~/Dev/AccountingAgent` (pacote Python `accounting-agent`, módulo `accounting_agent`).
-   Linguagem: Python `>=3.12` (ambiente local fixado em Python `3.13`, alinhado ao notebook da Aula 1).
-   Gerenciador de ambiente e dependências: `uv`.
-   Não utilizar Conda.
-   Git para controle de versão.
-   `langchain-core` e `langchain-openai` para abstrações e integração
    com modelos.
-   Pydantic para schemas e validação estrutural.
-   pytest para testes.
-   Ruff para lint e verificações de qualidade.

Os comandos devem ser executados preferencialmente com `uv run`.

## 4. Fluxo funcional esperado

Fluxo de alto nível:

1.  Receber uma solicitação contábil em linguagem natural.
2.  Enviar a solicitação ao Planner.
3.  O Planner produzir um plano estruturado, validado por schema
    Pydantic, usando `with_structured_output()`.
4.  Registrar o plano antes de executar chamadas de ferramentas.
5.  Iniciar o Agent Loop explícito.
6.  O agente consultar o plano de contas por meio da ferramenta
    apropriada.
7.  O agente preparar o lançamento contábil com partidas dobradas.
8.  A ferramenta de registro executar validações determinísticas.
9.  Se válido, persistir o lançamento e retornar o resultado.
10. Se inválido, retornar erros estruturados para permitir correção ou
    encerramento controlado.
11. Registrar o histórico de execução, chamadas de ferramentas,
    validações e resultado final.

O fluxo deve ser auditável. O estado do loop deve permitir identificar
mensagens, plano, iterações, ferramentas chamadas, erros recuperados e
status final.

## 5. Cenários contábeis de referência

A operação A é obrigatória. As operações B e C são opcionais para
experimentação.

### Operação A --- Pagamento de aluguel

-   Descrição: pagamento do aluguel do escritório referente a novembro
    de 2026.
-   Valor: R\$ 2.500,00.
-   Meio de pagamento: transferência bancária.
-   Deve gerar débito na despesa de aluguel e crédito em bancos,
    conforme o plano de contas.

### Operação B --- Compra de material de escritório

-   Descrição: compra de material de escritório à vista.
-   Valor: R\$ 480,00.
-   Meio de pagamento: dinheiro.
-   Deve gerar débito na despesa de material de escritório e crédito em
    caixa.

### Operação C --- Recebimento de cliente

-   Descrição: recebimento de cliente referente a duplicata.
-   Valor: R\$ 1.200,00.
-   Meio de recebimento: depósito em conta bancária.
-   Deve gerar débito em bancos e crédito em clientes/duplicatas a
    receber.

Não adicionar informações que não estejam disponíveis no cenário.
Histórico e justificativa do lançamento devem ser claros e coerentes com
a solicitação.

## 6. Plano de contas externo

Arquivo de referência: `data/plano_de_contas.json`.

Conteúdo inicial:

  Código   Conta                            Grupo
  -------- -------------------------------- ---------
  1.1.1    Caixa                            Ativo
  1.1.2    Bancos conta movimento           Ativo
  1.1.3    Clientes (duplicatas a receber)  Ativo
  2.1.1    Fornecedores                     Passivo
  3.1.1    Receita de serviços              Receita
  4.1.1    Despesa com material de escritório Despesa
  4.1.2    Despesa com aluguel              Despesa

### Regra crítica

O plano de contas não deve ser inserido diretamente no prompt de
sistema, nas instruções do Planner ou em contexto fixo do LLM. O modelo
deve consultar as contas necessárias por meio da ferramenta
`consultar_plano_de_contas`.

## 7. Ferramentas mínimas

### 7.1 `consultar_plano_de_contas`

Responsabilidade: consultar o arquivo externo do plano de contas.

Deve suportar, no mínimo:

-   Listagem de contas.
-   Busca por termo.
-   Busca por grupo.
-   Busca por código.

A ferramenta deve retornar dados estruturados, suficientes para o agente
selecionar as contas adequadas. Tratar erros de arquivo, formato e
ausência de resultados de forma explícita.

### 7.2 `registrar_lancamento`

Responsabilidade: receber as partidas dobradas, validar e persistir o
lançamento.

Deve:

-   Receber dados estruturados.
-   Validar contas e valores.
-   Validar equilíbrio entre débitos e créditos.
-   Validar histórico e justificativa.
-   Persistir somente após validação positiva.
-   Retornar confirmação ou erros estruturados.

## 8. Validação contábil determinística

A validação não pode depender da avaliação do LLM.

Regras mínimas:

-   Utilizar `Decimal` para todos os valores monetários.
-   Todos os valores devem ser maiores que zero.
-   Todas as contas informadas devem existir no plano de contas.
-   Deve haver pelo menos uma partida de débito e uma de crédito.
-   A soma dos débitos deve ser exatamente igual à soma dos créditos.
-   Não aceitar lançamento sem histórico e justificativa.
-   Rejeitar partidas que produzam anulação sem sentido, como débito e
    crédito idênticos na mesma conta, quando isso descaracterizar o
    lançamento.
-   Retornar erros objetivos, identificáveis e estruturados.
-   Não persistir lançamentos inválidos.

A regra de igualdade deve ser exata com `Decimal`, sem tolerância
baseada em ponto flutuante.

## 9. Planner e Agent Loop

### Planner

-   Receber a solicitação do usuário.
-   Produzir um plano estruturado com Pydantic contendo extração semântica e uma lista ordenada de etapas (`etapas: list[EtapaPlano]`).
-   Utilizar `with_structured_output()`.
-   Identificar operação, valor, meio de pagamento/recebimento, intenção
    contábil e informações ausentes.
-   Não inventar contas: deve orientar a consulta à ferramenta.
-   Registrar/apresentar o plano antes das chamadas de ferramentas.

### Agent Loop

Implementar um loop explícito, não uma abstração opaca que impeça
auditoria.

O estado deve contemplar, conforme adequado:

-   Solicitação original.
-   Plano produzido.
-   Mensagens e histórico.
-   Número da iteração.
-   Chamadas e resultados de ferramentas.
-   Erros encontrados e recuperados.
-   Resultado da validação.
-   Status final.

Configurar limite máximo de iterações (padrão `max_iterations = 8`,
configurável via `AGENT_MAX_ITERATIONS`). Ao atingir o limite, encerrar com status claro,
sem loop infinito e sem registrar lançamento não validado.

Utilizar `bind_tools()` para disponibilizar ferramentas ao modelo,
preservando o controle explícito do loop.

## 10. Estratégia de LLM e fallback

Implementar uma factory de LLM com fallback entre provedores/modelos:

1.  OpenAI --- modelo primário: `gpt-6-luna`.
2.  OpenAI --- modelo secundário: `gpt-5-mini`.
3.  OpenRouter --- modelo configurado por variável de ambiente.

Variáveis previstas:

``` env
OPENAI_API_KEY=
OPENAI_PRIMARY_MODEL=gpt-6-luna
OPENAI_FALLBACK_MODEL=gpt-5-mini

OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=
```

### Regras de fallback

-   Pular provedores que não tenham a chave necessária configurada.
-   Acionar fallback em falhas de infraestrutura/API, como timeout, HTTP
    429, erros 5xx, modelo indisponível e falhas de parsing/saída
    estruturada, conforme aplicável.
-   Não acionar fallback para erros de negócio ou validação contábil
    determinística.
-   Registrar qual provedor/modelo foi utilizado e o motivo de cada
    fallback.
-   Preservar compatibilidade com `with_structured_output()` e
    `bind_tools()` em todos os provedores.
-   Não remover silenciosamente recursos necessários ao fluxo para
    acomodar um provedor incompatível. Documentar incompatibilidades e
    apresentar alternativa para aprovação.
-   Verificar a disponibilidade e compatibilidade efetivas do
    identificador `gpt-6-luna` no ambiente de execução. Não substituí-lo
    silenciosamente.

## 11. Estrutura de diretórios prevista

A estrutura pode ser refinada na Etapa 1, mas deve preservar a separação
de responsabilidades.

``` text
AccountingAgent/
├── AGENTS.md
├── DEVELOPMENT_SPEC.md
├── README.md
├── LICENSE
├── .env.example
├── .gitignore
├── .python-version
├── pyproject.toml
├── data/
│   └── plano_de_contas.json
├── scripts/
│   └── experimentos_aula_1.py
├── docs/
│   ├── SPEC.md
│   ├── CONTEXT.md
│   ├── HANDOFF.md
│   ├── experimentos.md
│   ├── experiments/
│   ├── relatorio_ciclo_1/
│   └── adr/
│       ├── 0000-template.md
│       ├── 0001-stack-python-uv-langchain.md
│       ├── 0002-validacao-decimal-plano-contas.md
│       ├── 0003-planner-agent-loop-falhas.md
│       └── 0004-fallback-openai-openrouter.md
├── src/
│   └── accounting_agent/
│       ├── __init__.py
│       ├── config.py
│       ├── domain/
│       ├── llm/
│       ├── tools/
│       ├── agents/
│       ├── skills/
│       └── cli.py
└── tests/
    ├── unit/
    └── integration/
```

A estrutura definitiva e a responsabilidade de cada módulo devem ser
propostas e aprovadas na Etapa 1 antes da implementação.

## 12. Testes e qualidade

Criar testes unitários e de integração para:

-   Schemas e validação de dados.
-   Cálculos e igualdade de débitos/créditos com `Decimal`.
-   Conta inexistente.
-   Valor zero ou negativo.
-   Lançamento desequilibrado.
-   Histórico/justificativa ausentes.
-   Ferramenta de consulta ao plano de contas.
-   Ferramenta de registro e persistência.
-   Factory e fallback de LLM.
-   Planner e saída estruturada.
-   Agent Loop, recuperação de falhas e limite de iterações.

Comandos previstos:

``` bash
uv run pytest
uv run ruff check .
```

Testes que dependam de serviços externos devem ser identificados como
integração (por exemplo, `@pytest.mark.integration`) e não devem impedir
a execução dos testes unitários sem credenciais.

Mocks e fakes podem ser usados nos testes, nunca como substitutos
silenciosos de chamadas reais na execução normal.

## 13. Segurança e configuração

-   Manter `.env` fora do Git.
-   Manter `.env.example` atualizado, sem valores secretos.
-   Não inserir chaves, tokens ou credenciais no código.
-   Não imprimir segredos em logs, mensagens de erro ou evidências.
-   Validar variáveis de ambiente e apresentar mensagens claras quando
    estiverem ausentes.
-   Não versionar dados sensíveis ou credenciais.

## 14. Git e commits

-   Inicializar o repositório na branch `main`.
-   Utilizar Conventional Commits.
-   Fazer commits pequenos e coerentes, por módulo ou entrega.
-   Não incluir arquivos temporários, ambientes virtuais, caches ou
    segredos.
-   Ao final, preparar a versão `v0.4` somente depois de testes,
    documentação e revisão.

## 15. Documentação e memória do projeto

Manter obrigatoriamente:

-   `README.md`: apresentação, instalação, configuração, execução e
    testes.
-   `docs/SPEC.md`: especificação técnica de referência.
-   `docs/CONTEXT.md`: estado técnico vivo do projeto.
-   `docs/HANDOFF.md`: ponto de continuidade para próxima sessão/agente.
-   `docs/adr/`: decisões arquiteturais.
-   `docs/experiments/` e `docs/relatorio_ciclo_1/`: experimentos,
    evidências e relatório.

O projeto também utiliza o MCP de memória `ai-memory`, quando disponível
no ambiente. Antes de criar arquivos ou código, consultar a memória
existente relacionada a `accounting-agent`. Utilizar tags consistentes,
como `accounting-agent`, `ciclo-1`, `architecture`, `adr`, `handoff` e
`decisions`.

Atualizar a memória, `docs/CONTEXT.md` e `docs/HANDOFF.md` ao concluir
etapas ou tomar decisões relevantes. Se o MCP não estiver disponível,
informar a limitação e manter a documentação local atualizada, sem
alegar que a memória externa foi atualizada.

## 16. Etapas de desenvolvimento

### Etapa 1 --- Alinhamento e planejamento técnico

**Não criar código nem implementar funcionalidades nesta etapa.**

1.  Ler `AGENTS.md` e esta especificação.
2.  Consultar a memória `ai-memory`, se disponível.
3.  Inspecionar o conteúdo atual do workspace e o estado do Git.
4.  Identificar arquivos e decisões já existentes; não sobrescrever
    trabalho existente.
5.  Propor arquitetura e estrutura de diretórios.
6.  Definir schemas Pydantic.
7.  Definir assinaturas e contratos das ferramentas.
8.  Definir o desenho do Planner e do Agent Loop.
9.  Definir estratégia de fallback e compatibilidade dos provedores.
10. Propor dependências e configuração do `pyproject.toml`.
11. Definir estratégia de testes e critérios de aceite.
12. Registrar decisões e pendências em uma proposta clara.
13. Apresentar o resultado para aprovação explícita do usuário.

**Critério de saída:** aprovação explícita do usuário. Não avançar para
a Etapa 2 sem essa aprovação.

### Etapa 2 --- Fundação e domínio

Após aprovação:

-   Criar/configurar o projeto com `uv`.
-   Criar estrutura de pastas e documentação inicial.
-   Implementar configuração e domínio contábil.
-   Criar `data/plano_de_contas.json`.
-   Implementar validação determinística com `Decimal`.
-   Implementar testes unitários do domínio.
-   Executar e registrar os testes.

### Etapa 3 --- LLM, ferramentas e agente

-   Implementar factory de LLM e fallback.
-   Implementar `consultar_plano_de_contas`.
-   Implementar `registrar_lancamento`.
-   Implementar Planner com saída estruturada.
-   Implementar Agent Loop explícito e limitado.
-   Implementar CLI.
-   Implementar logs e rastreabilidade.
-   Criar testes unitários e de integração aplicáveis.
-   Executar e registrar os testes.

### Etapa 4 --- Experimentos e fechamento do ciclo

-   Executar os experimentos da Aula 1.
-   Executar a operação A obrigatória.
-   Executar B e C se estiverem no escopo e houver condições.
-   Registrar entradas, planos, chamadas de ferramentas, validações e
    resultados.
-   Produzir relatório do Ciclo 1.
-   Atualizar README, SPEC, CONTEXT, HANDOFF, ADRs e memória.
-   Revisar Git e preparar a tag `v0.4`.

## 17. Critérios de aceite da versão 0.4

A versão será considerada concluída quando:

-   O projeto estiver estruturado e executável com `uv`.
-   O plano de contas estiver externo e for consultado por ferramenta.
-   O Planner gerar um plano estruturado.
-   O Agent Loop executar ferramentas com limite de iterações e
    rastreabilidade.
-   O lançamento da operação A for processado corretamente.
-   A validação determinística impedir lançamentos inválidos.
-   O registro só ocorrer após validação positiva.
-   O fallback estiver implementado e documentado, respeitando as
    limitações dos provedores.
-   Os testes definidos forem executados e seus resultados registrados.
-   A documentação e o handoff refletirem o estado real do projeto.
-   A versão estiver revisada e pronta para tag `v0.4`.

## 18. Entregas esperadas

-   Código-fonte organizado.
-   Arquivo externo do plano de contas.
-   Ferramentas funcionais.
-   Planner e Agent Loop.
-   Factory de LLM com fallback.
-   CLI executável.
-   Testes unitários e de integração.
-   Documentação de uso e arquitetura.
-   ADRs.
-   Evidências dos experimentos.
-   Relatório do Ciclo 1.
-   Estado atualizado em `CONTEXT.md`, `HANDOFF.md` e ai-memory, quando
    disponível.
