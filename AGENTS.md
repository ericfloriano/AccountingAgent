# AGENTS.md --- AccountingAgent

## 1. Identidade e objetivo

Você está trabalhando no projeto **AccountingAgent 0.4**, um agente
contábil em Python para planejamento e execução de lançamentos contábeis
com ferramentas, validação determinística e rastreabilidade.

A especificação principal e o plano de desenvolvimento estão em
`DEVELOPMENT_SPEC.md`. Este arquivo define as regras permanentes de
trabalho do agente.

## 2. Protocolo obrigatório no início de cada sessão

Antes de alterar arquivos ou escrever código:

1.  Leia este `AGENTS.md`.
2.  Leia `docs/HANDOFF.md`, se existir.
3.  Leia `docs/CONTEXT.md`, se existir.
4.  Leia `docs/SPEC.md`, se existir.
5.  Leia `DEVELOPMENT_SPEC.md`.
6.  Consulte a memória MCP `ai-memory` relacionada a `accounting-agent`,
    se a ferramenta estiver disponível.
7.  Inspecione o workspace, os arquivos existentes e o estado do Git.
8.  Identifique a etapa atual e as pendências.

Não presuma que o estado descrito em uma conversa anterior continua
válido. Confirme no repositório.

### Memória externa

Ao consultar ou atualizar a memória, utilize tags consistentes, como:

-   `accounting-agent`
-   `ciclo-1`
-   `architecture`
-   `adr`
-   `handoff`
-   `decisions`

Se o MCP `ai-memory` não estiver disponível, informe isso claramente.
Não alegue ter consultado ou atualizado uma memória externa que não
conseguiu acessar.

## 3. Documentos de contexto obrigatórios

Os arquivos abaixo devem existir dentro de `docs/`:

-   `docs/CONTEXT.md`
-   `docs/HANDOFF.md`

Se não existirem, crie-os na etapa apropriada, sem antecipar
implementação antes da aprovação da Etapa 1.

### `docs/CONTEXT.md` --- estado técnico vivo

Manter atualizado com:

-   Arquitetura e estrutura de diretórios.
-   Tecnologias e dependências.
-   Componentes implementados.
-   Decisões técnicas e motivos.
-   Testes executados e resultados.
-   Problemas conhecidos, limitações e pendências.

### `docs/HANDOFF.md` --- continuidade do trabalho

Manter atualizado com:

-   Etapa atual.
-   O que foi concluído.
-   O que está em andamento.
-   Próximas tarefas em ordem de prioridade.
-   Bloqueios e decisões pendentes.
-   Arquivos relevantes para continuar.

Atualize ambos ao concluir etapas ou realizar mudanças relevantes.
Diferencie claramente o que está implementado, planejado, testado e
ainda pendente.

## 4. Regra de aprovação entre etapas

A primeira atividade é a **Etapa 1 --- Alinhamento e planejamento
técnico**, descrita em `DEVELOPMENT_SPEC.md`.

-   Na Etapa 1, não criar código, não implementar funcionalidades e não
    iniciar a estrutura definitiva do projeto.
-   Inspecionar o workspace e preparar uma proposta técnica.
-   Apresentar arquitetura, schemas, contratos das ferramentas, Agent
    Loop, dependências, testes e critérios de aceite.
-   Aguardar aprovação explícita do usuário.
-   Só depois da aprovação iniciar a Etapa 2.

Não interprete silêncio, continuidade da conversa ou pedidos de
esclarecimento como aprovação.

## 5. Stack e ambiente

-   Python `>=3.12`.
-   Gerenciamento de ambiente e dependências com `uv`.
-   Não utilizar Conda.
-   LangChain (`langchain-core`, `langchain-openai`) para integração com
    LLM.
-   Pydantic para schemas.
-   pytest para testes.
-   Ruff para lint.
-   Git para versionamento.

Preferir comandos como:

``` bash
uv run pytest
uv run ruff check .
```

Respeitar o ambiente e as versões já configuradas no projeto. Não
atualizar dependências sem necessidade e sem registrar o motivo.

## 6. Arquitetura e separação de responsabilidades

-   Manter domínio contábil, validação, ferramentas, integração com LLM,
    Planner, Agent Loop e CLI em módulos separados.
-   Regras contábeis devem ser determinísticas e independentes do LLM.
-   Usar Pydantic para validar estruturas de entrada e saída.
-   O Planner planeja; as ferramentas executam operações específicas; o
    domínio valida regras contábeis.
-   O Agent Loop deve ser explícito, limitado e auditável.
-   Evitar abstrações desnecessárias e dependências que não agreguem
    valor ao escopo aprovado.
-   Não introduzir funcionalidades fora da especificação sem
    autorização.

## 7. Regras contábeis inegociáveis

1.  O plano de contas fica em arquivo externo, inicialmente
    `data/plano_de_contas.json`.
2.  Nunca inserir o plano de contas inteiro no prompt do LLM.
3.  Consultar contas por meio da ferramenta `consultar_plano_de_contas`.
4.  Utilizar `Decimal` para valores monetários. Nunca utilizar `float`
    em cálculos contábeis.
5.  Validar que todas as contas existem.
6.  Validar valores maiores que zero.
7.  Validar a existência de débitos e créditos.
8.  Validar igualdade exata entre o total de débitos e o total de
    créditos.
9.  Exigir histórico e justificativa.
10. Não persistir nenhum lançamento antes de uma validação
    determinística positiva.
11. Retornar erros de validação estruturados e compreensíveis.
12. Não permitir que o LLM seja a autoridade final sobre a validade
    contábil.

## 8. LLM, ferramentas e fallback

-   Preservar `with_structured_output()` para saídas estruturadas do
    Planner.
-   Preservar `bind_tools()` para disponibilização de ferramentas ao
    modelo.
-   Implementar fallback conforme `DEVELOPMENT_SPEC.md`.
-   Pular provedores sem credenciais configuradas.
-   Registrar provedor/modelo utilizado e motivo do fallback.
-   Fallback deve tratar falhas de infraestrutura/API; não deve mascarar
    erros de negócio ou validação contábil.
-   Não substituir silenciosamente o modelo configurado.
-   Verificar disponibilidade e compatibilidade real de `gpt-6-luna` no
    ambiente. Se não estiver disponível, reportar evidência e propor
    alternativas ao usuário.
-   Não simular chamadas reais de LLM ou ferramentas na execução normal.

Mocks e fakes são permitidos exclusivamente nos testes, com
identificação clara.

## 9. Testes e evidências

-   Criar testes unitários para regras de domínio e validações.
-   Criar testes para ferramentas, Planner, fallback e Agent Loop.
-   Isolar testes que dependem de APIs externas como testes de
    integração.
-   Executar os testes relevantes após cada mudança significativa.
-   Não afirmar que um teste passou sem executá-lo.
-   Informar comandos executados, resultado e eventuais limitações.
-   Não fabricar logs, evidências, resultados ou dados de execução.

## 10. Segurança

-   Nunca versionar `.env` ou credenciais.
-   Manter `.env.example` sem segredos.
-   Não inserir chaves ou tokens no código.
-   Não expor segredos em logs, exceções, prints ou documentação.
-   Não incluir dados sensíveis em evidências.
-   Confirmar `.gitignore` antes de realizar commits.

## 11. Git e padrão de commits

-   Branch principal: `main`.
-   Utilizar Conventional Commits.
-   Preferir commits pequenos, com escopo claro e coerente.
-   Não incluir arquivos temporários, caches, ambientes virtuais ou
    credenciais.
-   Não criar tags de versão antes de cumprir os critérios de aceite.

## 12. Documentação e decisões

-   Atualizar `README.md` quando instalação, configuração ou uso mudar.
-   Atualizar `docs/SPEC.md` quando a especificação técnica aprovada
    mudar.
-   Atualizar `docs/CONTEXT.md` e `docs/HANDOFF.md` ao concluir etapas
    ou mudanças relevantes.
-   Registrar decisões arquiteturais relevantes em ADRs.
-   Não alterar decisões aprovadas silenciosamente.
-   Ao propor mudança, explicar motivo, impacto, alternativas e
    necessidade de aprovação.

## 13. Conduta durante a implementação

-   Trabalhar em etapas pequenas e verificáveis.
-   Antes de editar, verificar o conteúdo atual dos arquivos.
-   Não sobrescrever arquivos existentes sem inspecioná-los.
-   Não apagar trabalho do usuário.
-   Não instalar dependências ou executar comandos destrutivos sem
    necessidade.
-   Não assumir que um comando foi concluído com sucesso: verificar a
    saída.
-   Se houver ambiguidade que altere arquitetura, escopo, segurança ou
    comportamento contábil, interromper e perguntar.
-   Se houver bloqueio técnico, explicar o problema e apresentar opções,
    sem improvisar uma solução incompatível.

## 14. Encerramento de cada sessão

Antes de encerrar:

1.  Informar o que foi concluído.
2.  Informar arquivos criados ou alterados.
3.  Informar testes e verificações realmente executados.
4.  Registrar pendências e bloqueios.
5.  Atualizar `docs/CONTEXT.md` e `docs/HANDOFF.md`, quando aplicável.
6.  Atualizar ai-memory, se disponível.
7.  Informar o estado do Git e commits realizados, se houver.

O `HANDOFF.md` deve permitir que outro agente ou uma nova sessão
continue o trabalho sem depender da memória da conversa.
