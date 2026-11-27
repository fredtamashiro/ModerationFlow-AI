# Observability - ModerationFlow AI

## Langfuse (API de moderacao e avaliacao LLM)

O Langfuse e opcional. O endpoint `POST /moderation/comments/{id}/analyze` cria a observacao raiz `moderation.analyze` e spans filhos somente para os nos que o LangGraph executa. Isso permite visualizar o caminho real, a duracao, a rota, o uso do critico e o encaminhamento obrigatorio para revisao humana. Os registros `moderation_runs` e `moderation_steps` no PostgreSQL continuam sendo a auditoria persistente da aplicacao; os traces nao substituem essa auditoria.

Os modos de avaliacao com LLM registram uma generation `moderation.llm.risk_analyzer`, com estrategia, versao local do prompt, validade do schema, modelo e contagem de tokens quando informada pelo provedor. A instrumentacao manual usa o SDK Python 5.2.0 e exporta somente os spans Langfuse criados explicitamente. O projeto conserva o experimento LangSmith descrito abaixo, que tem configuracao e politica de dados independentes.

Configuracao em `backend/.env` ou no ambiente do deploy:

```text
LANGFUSE_TRACING_ENABLED=false
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_BASE_URL=https://cloud.langfuse.com
LANGFUSE_SAMPLE_RATE=1.0
OTEL_SERVICE_NAME=moderation-flow-backend
```

Para ativar, preencha as duas chaves, defina `LANGFUSE_TRACING_ENABLED=true`, ajuste a URL para a regiao do seu projeto e reinicie o backend. `LANGFUSE_SAMPLE_RATE` aceita valores entre 0 e 1. No Docker, reconstrua a imagem do backend depois de alterar `requirements.txt`. A exportacao e assincrona; um trace pode demorar alguns segundos para aparecer. Nao e necessario subir um servidor Langfuse no Compose.

Os spans enviam apenas metadados operacionais: comprimento do comentario, status, duracao, rota, risco, categoria, acao recomendada, contagem de diretrizes, uso do critico e tokens do provedor. Nao enviam texto de comentario, nome do autor, IDs de comentario/run, diretrizes, prompt, resposta, justificativa ou mensagem de excecao. Uma falha de tracing registra apenas o tipo do erro e nao altera a decisao de moderacao nem o resultado da avaliacao. A recomendacao da IA ainda exige decisao humana.

O Langfuse nao recebe texto suficiente para diagnosticar a semantica de um caso individual; use os registros protegidos da aplicacao conforme a politica de acesso. Custos nao sao calculados pelo backend e dependem do preco cadastrado para o modelo no Langfuse. A contagem de tokens fica ausente quando o provedor nao a retorna.

## LangSmith experiment

### Versao e etapas da resposta LLM

`moderation/llm/prompt.py` define `PROMPT_VERSION = "risk_analyzer.v1"`. O identificador aparece no span operacional do Langfuse; o texto do prompt nao aparece nele. Qualquer ajuste no prompt requer nova versao e avaliacao propria. A spec 053 preservou o texto, o modelo configurado e a ordem das regras.

A resposta bruta do provedor inclui conteudo, metadados e contagem de tokens. O parser estruturado produz `parsed`; um erro de parsing ou `parsed` ausente interrompe a estrategia. `normalization.py` padroniza campos e referencias, chama `calibration.py` para ajustar politicas e casos especificos da estrategia e valida o resultado final com `LLMRiskAnalyzerResponse`. Somente essa saida validada e retornada ao runner. Erros de schema ou do provedor propagam para o tratamento de falhas da avaliacao; eles nao viram uma aprovacao.

O Langfuse recebe apenas estrategia, versao, modelo, tokens, status e classificacoes finais permitidas. O LangSmith experimental recebe prompt, comentario, diretrizes, resposta bruta, saida validada e erro quando habilitado. Sao instrumentacoes independentes: a politica de privacidade do Langfuse nao cobre o LangSmith. As duas tentam preservar o resultado da inferencia quando o SDK de tracing falha.

### Objetivo

Adicionar observabilidade opcional para o experimento `llm_risk_analyzer`, sem alterar o baseline heuristico nem o fluxo principal de producao.

### Variaveis de ambiente

```text
LANGSMITH_TRACING=false
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=moderation-flow-ai-dev
LANGSMITH_ENDPOINT=
```

### Como habilitar

1. Defina `LANGSMITH_TRACING=true`.
2. Preencha `LANGSMITH_API_KEY`.
3. Opcionalmente ajuste `LANGSMITH_PROJECT`.
4. Ajuste `LANGSMITH_ENDPOINT` apenas se estiver usando um endpoint especifico. Se o valor estiver vazio, o backend usa o endpoint padrao do LangSmith.

Se `LANGSMITH_TRACING=false` ou `LANGSMITH_API_KEY` estiver vazio, nenhum trace e enviado e o runner continua funcionando normalmente.

### Como executar avaliacao com traces

```bash
docker compose exec backend python scripts/evaluate_moderation.py --dataset blind --mode llm
docker compose exec backend python scripts/evaluate_moderation.py --dataset blind --mode compare
```

Nesta etapa, o tracing e aplicado apenas ao experimento LLM.

### O que e registrado

Inputs:

- `comment`
- `prompt`
- `guidelines`

Metadados:

- `dataset`
- `mode`
- `example_id`
- `expected_category`
- `expected_risk_level`
- `expected_action`
- `expected_policy_rules`
- `predicted_category`
- `predicted_risk_level`
- `predicted_action`
- `predicted_policy_references`
- `latency_ms`
- `schema_valid`

Outputs:

- resposta bruta do LLM;
- saida parseada;
- erro de schema ou parsing, quando existir.

### Cuidados de privacidade

- nao enviar dados pessoais reais sem necessidade;
- nao enviar e-mails, CPF, telefone, tokens, senhas ou identificadores sensiveis;
- em producao, aplicar masking ou redaction antes de enviar traces;
- manter LangSmith habilitado apenas em desenvolvimento e avaliacao por enquanto.

Os datasets atuais sao sinteticos e curados, entao o comentario do dataset pode ser enviado no experimento atual. Isso nao deve ser generalizado para comentarios reais em producao sem revisao de privacidade.

### Como desabilitar

Defina:

```text
LANGSMITH_TRACING=false
```

Ou deixe `LANGSMITH_API_KEY` vazio.

## Fail-open behavior

LangSmith is optional and best-effort.

If tracing fails due to quota, network, timeout, authentication or endpoint errors,
the system logs a warning and continues without tracing.

Observability failures must not interrupt LLM inference or evaluation.
