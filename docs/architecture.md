# Arquitetura atual — ModerationFlow AI

Este documento descreve o código existente. O [runbook](development-runbook.md) registra a visão de longo prazo; o [roteiro de refatoração](architecture/refactoring-roadmap.md) define as próximas mudanças. A decisão sobre qual estratégia usar no fluxo principal está em [ADR-001](architecture/adr-001-moderation-strategy-decision.md).

## Componentes e limites

```mermaid
flowchart LR
    Publica[Landing e demo pública<br/>Next.js, somente leitura]
    Admin[Área administrativa<br/>Next.js]
    API[Rotas FastAPI<br/>autenticação admin]
    Service[Casos de uso de moderação]
    Graph[Grafo LangGraph<br/>heurístico]
    Repo[Persistência SQL por entidade]
    DB[(PostgreSQL)]
    Eval[CLI de avaliação]
    LLM[Experimentos LLM<br/>saída Pydantic]

    Admin --> API --> Service
    Service --> Repo --> DB
    Service --> Graph
    Eval --> Graph
    Eval --> Repo
    Eval --> LLM
    Publica --> Demo[Dados sintéticos locais]
```

- `frontend/app/page.tsx` apresenta o projeto. As rotas `/demo` usam dados sintéticos e são somente leitura. A área `/admin/moderation` usa `frontend/services/moderationApi.ts` para chamar a API protegida.
- `backend/app/moderation/router.py` define as rotas administrativas. `require_admin_user` valida token JWT enviado por cookie ou bearer antes de executar os handlers.
- `backend/app/moderation/queries.py` valida filtros e compõe as consultas; `analysis.py` orquestra o grafo e seu fallback; `review.py` decide a associação com o run, concordância e feedback humano. `errors.py` define falhas esperadas sem depender de FastAPI. `api_errors.py`, registrado em `main.py`, traduz essas falhas para os mesmos status e detalhes HTTP das rotas existentes.
- `backend/app/moderation/persistence/` contém SQL separado em `comments.py`, `guidelines.py`, `runs.py`, `run_lifecycle.py` e `decisions.py`. A CLI de avaliação consulta diretrizes por `persistence/guidelines.py`. Os antigos `service.py` e `repository.py` foram removidos, sem fachada de compatibilidade.
- PostgreSQL guarda comentários, diretrizes, execuções, etapas, decisões e feedback. O `docker-compose.yml` atual sobe PostgreSQL, backend e frontend; não há serviço Redis ativo.

### Limites das transações

- `persistence/run_lifecycle.py` abre uma transação para criar o run e marcar o comentário como `analyzing`, outra para salvar etapas, resultado e status `waiting_human_review`, e outra para registrar o fallback de falha. Uma falha na gravação das etapas desfaz a conclusão parcial antes do fallback.
- `review.py` abre uma única transação, bloqueia o comentário, valida o run selecionado e grava decisão, status e feedback. As funções SQL que recebem essa sessão não abrem outra sessão nem fazem commit próprio.
- Consultas de leitura abrem sessões curtas em seus módulos de persistência. `router.py` apenas encaminha entradas e respostas; não executa SQL. O grafo não conhece sessões nem erros HTTP.

## Análise no fluxo principal

`POST /admin/moderation/comments/{comment_id}/analyze` carrega o comentário, cria uma execução, carrega diretrizes e passa esse conjunto como estado inicial ao grafo. O grafo executa `input_guard`, `intent_router`, uma rota condicional, `guideline_retriever`, `risk_analyzer`, `confidence_gate`, opcionalmente `critic_agent`, e `decision_builder`. A sequência realmente executada é salva em `moderation_steps`.

O fluxo principal é **heurístico e determinístico**. `guideline_retriever` escolhe regras estruturadas por rota e termos do comentário; a análise atual não usa busca vetorial. `critic_agent` é o nome do nó que reavalia a recomendação por regras determinísticas, sem uma chamada LLM.

O grafo está dividido por responsabilidade em `backend/app/moderation/graph/`:

| Módulo | Responsabilidade |
| --- | --- |
| `state.py` | Estado tipado e tipos de diretrizes e etapas. |
| `common.py` | Normalização de texto, busca de termos e construção de etapas usadas por mais de um nó. |
| `guard.py` | Validação da entrada e fallback inicial. |
| `routing.py` | Termos e decisão de rota inicial. |
| `paths.py` | Resultado preliminar dos caminhos rápido, baixo risco, ambíguo e fallback. |
| `retrieval.py` | Seleção e trechos de diretrizes por rota e termos. |
| `risk.py` | Categoria, risco, confiança, ação sugerida e referências de política. |
| `critic.py` | Gate de confiança e revisão crítica determinística. |
| `decision.py` | Consolidação da recomendação após eventual revisão crítica. |
| `workflow.py` | Único ponto de montagem das arestas condicionais e spans dos nós. |

A separação da spec 051 preservou os corpos das funções e os nomes dos nós. O teste de paridade registra saídas e metadados de etapas antes da extração; durações são excluídas da comparação.

Uma análise concluída grava recomendação, referências às regras, metadados e etapas da execução. O comentário fica em `waiting_human_review`. Mesmo quando a recomendação é `approve`, o grafo não altera o status para aprovado nem grava uma decisão humana.

## Revisão humana e auditoria

O Human-in-the-Loop da V1 ocorre **após** a execução do grafo, por `POST /admin/moderation/comments/{comment_id}/decisions`. O grafo não usa `interrupt`, checkpointer ou retomada de execução. O moderador registra uma decisão; o serviço grava decisão, status do comentário e exemplo de feedback na mesma transação.

O formulário envia `reviewed_run_id` quando mostra uma análise concluída. O serviço valida que ela pertence ao comentário e terminou, na mesma transação da decisão. Uma análise falha, em andamento ou de outro comentário é rejeitada. O backend não escolhe automaticamente o run mais recente: sem `reviewed_run_id`, a decisão é humana sem comparação com IA, mesmo que existam análises anteriores.

Cada decisão guarda o run revisado, a recomendação da IA e `was_ai_correct`. Este último campo significa apenas **concordância da ação sugerida com aquela decisão do moderador**; não mede acerto independente nem verdade de referência. Ele fica nulo quando a IA respondeu `needs_human_review` ou não há recomendação comparável. O feedback copia decisão, categoria e confiança da análise selecionada, além da categoria e nota humanas. Seu JSONB `metadata.provenance` contém `decision_id` e `run_id`, gerados pelo serviço; os valores enviados pelo cliente não podem substituir essa proveniência.

O histórico é append-only: cada envio cria uma nova decisão e um novo feedback. `flag` mantém o comentário em `waiting_human_review` e pode ser seguido por outra decisão. A tela lista todas as decisões e destaca a última; a comparação exibida usa a recomendação armazenada nessa decisão. Para contar revisões únicas em avaliação, agrupe pelo comentário ou pela decisão escolhida, pois reenvios contam como eventos distintos. A V1 não oferece chave de idempotência; uma regra de deduplicação exigiria spec própria.

Os registros no PostgreSQL são a trilha de auditoria da aplicação. Traces externos são auxiliares de diagnóstico e não substituem esses registros.

## Avaliação e observabilidade

`backend/scripts/evaluate_moderation.py` chama `evaluation/execution.py`, `comparison.py` e `reporting.py`. `dataset.py` valida exemplos; `prediction.py` seleciona uma das estrategias conhecidas; `metrics.py` agrega acertos, falhas e confusoes sem alterar previsoes. O modo heurístico executa o mesmo grafo em memória; os modos LLM usam `moderation/llm/` com saída estruturada validada por Pydantic. Todos os modos carregam as diretrizes do banco. A execução de avaliação não cria `moderation_runs` nem `moderation_steps` no PostgreSQL. Os datasets são curados e majoritariamente sintéticos; resultados não devem ser descritos como precisão de produção.

As estratégias LLM são experimentos separados do endpoint principal, conforme ADR-001. `Langfuse` é opcional para spans operacionais do grafo e da chamada LLM; a instrumentação atual exclui textos de comentário e prompt desses spans. `LangSmith` é opcional para o experimento LLM e tem uma política de dados própria, descrita em [observabilidade](observability.md). As specs 053 e 054 organizam esse código sem promover uma estratégia experimental.

## Fronteiras do experimento LLM (spec 053)

A avaliacao continua chamando as seis funcoes publicas de `moderation/llm/analyzer.py`. Esse modulo escolhe exemplos e monta o prompt de cada estrategia. `selection_guidance.py` monta apenas as orientacoes adicionais usadas nas variantes dinamicas. `provider.py` concentra a unica chamada estruturada ao OpenAI e os dois tracers opcionais. `normalization.py` transforma a resposta parseada em valores canonicos; `calibration.py` aplica as regras deterministicas de compatibilidade de politicas e os ajustes por estrategia. A validacao final usa `LLMRiskAnalyzerResponse`.

O grafo heuristico de producao nao importa esses modulos. A extracao manteve os mesmos prompts, ordem de calibracao, metadados de selecao e campos de resposta. A comparacao deterministica em `backend/tests/fixtures/llm_053_baseline.json` cobre seis estrategias e tres comentarios sinteticos por estrategia, incluindo hash das mensagens enviadas ao provedor. Nenhuma diferenca foi observada nesses 18 casos.

`PROMPT_VERSION` em `moderation/llm/prompt.py` identifica `risk_analyzer.v1` nos metadados operacionais. Uma alteracao de texto ou regras do prompt deve gerar nova versao e avaliacao separada; a spec 053 somente moveu responsabilidades.

## Falhas e limites conhecidos

- Entrada inválida ou rota não reconhecida segue para `fallback_human_review`. Ausência de diretriz suficiente resulta em `needs_human_review`, sem aprovação automática.
- Se o grafo falha após a criação da execução, o serviço tenta marcar a execução como falha e manter o comentário em `waiting_human_review`. Se essa persistência também falha, a API retorna erro e registra a falha; a recuperação operacional depende do banco.
- A análise e a decisão humana são chamadas separadas. A V1 não implementa um grafo persistente pausado à espera do moderador.
- A avaliacao continua a depender de diretrizes no PostgreSQL para execucoes reais da CLI; os testes deterministas usam exemplos e respostas sinteticos, sem banco ou OpenAI.

## Evolução controlada

Uma promoção de LLM ao fluxo principal exige evidência independente de qualidade, custo e latência, revisão de privacidade, fallback seguro e plano de reversão. Uma mudança para `interrupt`/checkpointer ou recuperação semântica de diretrizes requer spec e decisão arquitetural próprias. Nenhuma delas é pressuposto para as refatorações atuais.
