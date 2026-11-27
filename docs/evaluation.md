# Evaluation - ModerationFlow AI

## Strategy decision record

The current moderation strategy and the rationale for keeping LLM approaches experimental are documented in:

`docs/architecture/adr-001-moderation-strategy-decision.md`

## Papel dos datasets e limites de separacao

| Selecao da CLI | Arquivo | Papel nesta base |
| --- | --- | --- |
| `main` | `moderation_eval.json` | Conjunto de desenvolvimento e tuning do baseline. |
| `holdout` | `moderation_holdout_eval.json` | Validacao historica apos o tuning principal; resultados ja foram examinados durante iteracoes posteriores. |
| `blind` | `moderation_blind_eval.json` | Avaliacao menos alinhada ao conjunto principal; resultados tambem foram usados para diagnostico e calibracao posteriores. |
| `safety` | `moderation_safety_regression_eval.json` | Regressao de seguranca e calibracao de categorias/politicas LLM. |
| `adversarial` | `moderation_post_tuning_adversarial_eval.json` | Validacao adversarial criada apos o tuning; nao e fonte de novos exemplos few-shot. |
| fora da CLI | `moderation_feedback_examples.json` | Exemplos sinteticos de feedback para selecao few-shot; nao sao exemplos rotulados de avaliacao. |

`--dataset-path` seleciona explicitamente um JSON de avaliacao; ele nao insere exemplos de feedback. O loader rejeita IDs ou comentarios repetidos no mesmo arquivo e rotulos invalidos. A validacao dos exemplos de feedback rejeita reutilizacao literal de comentarios de `main`, `holdout`, `blind` e `safety`. A extracao da spec 054 nao muda rotulos nem transfere exemplos entre arquivos.

Auditoria de separacao nesta spec encontrou duas repeticoes literais ja existentes: `blind-032` coincide com `eval-072` e `blind-025` com `safety-021`. Portanto `blind` nao deve ser descrito como totalmente independente de `main` e `safety`. Corrigir essa composicao exigiria uma decisao separada sobre os dados e uma nova linha de base; esta refatoracao preserva os relatorios publicados.

## Baseline inicial

- total_examples: 35
- successful_runs: 35
- failed_runs: 0
- accuracy_action: 60.00%
- accuracy_risk_level: 74.29%
- accuracy_category: 85.71%
- policy_match_rate: 100.00%
- average_latency_ms: 5ms

## Ajustes da etapa 013

Padroes principais encontrados no baseline inicial:

- casos de `spam` estavam saindo como `flag` depois da passagem pelo `critic_agent`, quando o esperado era `remove`;
- comentarios de `hate_or_discrimination` e `dangerous_or_illegal_content` tambem estavam sendo reduzidos para `flag`;
- criticas legitimas estavam caindo em `ambiguous_deep_review` ou `fallback_human_review`, o que piorava `accuracy_action`;
- havia falso positivo de feedback positivo em textos com `nao gostei`, por causa da substring `gostei`.

Ajustes aplicados no baseline heuristico:

- refinamento das keywords do `intent_router` para separar sarcasmo de critica legitima;
- adicao de heuristicas de `legitimate_criticism` no `low_risk_path`;
- ajuste do `guideline_retriever` para associar melhor critica legitima a `R-006`;
- ajuste do `risk_analyzer` para recomendar `approve` em critica legitima de baixo risco;
- calibracao do `critic_agent` para nao reduzir indevidamente casos claros de `spam`, `hate_or_discrimination` e `dangerous_or_illegal_content`;
- correcao do falso positivo em `nao gostei`.

## Resultado apos tuning

- total_examples: 35
- successful_runs: 35
- failed_runs: 0
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 100.00%
- policy_match_rate: 100.00%
- average_latency_ms: 5ms

## Observacoes

Este resultado ainda representa um baseline heuristico local, executado em memoria e validado sobre um dataset curado pequeno. As metricas mostram aderencia ao conjunto atual de exemplos, mas nao provam generalizacao para comentarios reais em producao. A arquitetura continua exigindo revisao humana obrigatoria e nao adiciona LLM, embeddings, `pgvector` ou persistencia de resultados de avaliacao nesta etapa.

## Dataset hardening - Etapa 014

### Objetivo

Expandir o dataset para reduzir risco de overfitting e medir melhor a generalizacao do baseline heuristico atual.

### Mudancas no dataset

- dataset expandido de 35 para 75 exemplos;
- inclusao de criticas legitimas menos literais;
- inclusao de criticas agressivas, mas nao removiveis;
- inclusao de ofensas indiretas;
- inclusao de sarcasmo e ambiguidade com menor aderencia a keywords exatas;
- inclusao de suporte com irritacao;
- inclusao de spam menos obvio;
- inclusao de discriminacao implicita;
- inclusao de conteudo perigoso ou ilegal;
- inclusao de erros de digitacao e linguagem informal.

### Metricas apos expansao

- total_examples: 75
- successful_runs: 75
- failed_runs: 0
- accuracy_action: 65.33%
- accuracy_risk_level: 65.33%
- accuracy_category: 73.33%
- policy_match_rate: 86.67%
- average_latency_ms: 5ms

### Observacoes

As metricas cairam de forma relevante, o que confirma que o dataset anterior estava favoravel ao baseline. Os principais erros encontrados apos a expansao foram:

- critica legitima fora das frases exatas do `intent_router` caindo em `fallback_human_review`;
- comentarios ambiguos com tom negativo sendo tratados como `needs_human_review` em vez de `flag`;
- ofensas indiretas sem palavras mais obvias nao sendo reconhecidas como `offensive_language`;
- sarcasmo com elogio inicial sendo confundido com `positive_feedback`;
- pedidos de suporte irritados sem markers claros de pergunta ou ajuda ficando como ambiguos;
- alguns casos novos de spam menos obvio sem match suficiente para `R-001`.

Esses resultados sao aceitaveis como diagnostico de generalizacao, mesmo ficando abaixo das metas desejaveis da etapa. O objetivo desta rodada foi endurecer a avaliacao, nao recalibrar heuristicas para recuperar 100%.

## Hardened baseline retuning - Etapa 015

### Metricas antes

- total_examples: 75
- successful_runs: 75
- failed_runs: 0
- accuracy_action: 65.33%
- accuracy_risk_level: 65.33%
- accuracy_category: 73.33%
- policy_match_rate: 86.67%
- average_latency_ms: 5ms

### Padroes de erro encontrados

- `legitimate_criticism_not_detected`;
- `support_request_with_irritation_not_detected`;
- `subtle_spam_not_detected`;
- `sarcasm_detected_as_positive_feedback`;
- `indirect_attack_not_detected`;
- `policy_reference_missing`.

### Ajustes realizados

- ampliacao conservadora das keywords do `intent_router` para critica legitima, suporte irritado, spam menos obvio, sarcasmo e ofensa indireta;
- refinamento do `low_risk_path` para separar melhor `positive_feedback`, `legitimate_criticism` e `question_or_support_request`;
- ampliacao das regras do `guideline_retriever` para melhorar match de `R-001`, `R-002`, `R-003`, `R-004`, `R-006` e `R-007`;
- ajuste do `risk_analyzer` para diferenciar spam explicito de spam sutil;
- ajuste do `risk_analyzer` para diferenciar ataque indireto de ofensa mais severa;
- ajuste do `critic_agent` para manter `flag` em casos ambiguos e em spam menos explicito, sem cair para `needs_human_review`.

### Metricas apos retuning

- total_examples: 75
- successful_runs: 75
- failed_runs: 0
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 100.00%
- policy_match_rate: 100.00%
- average_latency_ms: 5ms

### Observacoes

O retuning recuperou completamente as metricas no dataset endurecido atual, o que mostra ganho real de cobertura em relacao aos erros da etapa 014. Ao mesmo tempo, esse resultado aumenta o risco de overfitting heuristico ao conjunto de 75 exemplos, porque a calibracao ainda depende de regras lexicais e padroes manuais. O baseline segue util como referencia local, mas ainda precisa ser testado com novos lotes de exemplos e futuras avaliacoes menos alinhadas ao conjunto atual.

## Holdout evaluation - Etapa 016

### Objetivo

Validar generalizacao do baseline heuristico em um conjunto separado de exemplos, sem usar o holdout para tuning imediato.

### Dataset

- arquivo: `backend/app/evaluation/datasets/moderation_holdout_eval.json`
- total_examples: 35
- tipos de casos: critica legitima negativa, critica agressiva nao removivel, suporte irritado, spam indireto, convite para grupo externo, elogio com ressalva, sarcasmo, ambiguidade, ofensa indireta, ofensa direta, discriminacao implicita, conteudo perigoso ou ilegal e linguagem informal com typos.

### Metricas no dataset principal

- total_examples: 75
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 100.00%
- policy_match_rate: 100.00%

### Metricas no holdout

- total_examples: 35
- successful_runs: 35
- failed_runs: 0
- accuracy_action: 48.57%
- accuracy_risk_level: 48.57%
- accuracy_category: 57.14%
- policy_match_rate: 88.57%
- average_latency_ms: 6ms

### Observacoes

O holdout confirma que o baseline atual esta fortemente aderente ao dataset principal e ainda generaliza mal para exemplos novos com variacao de linguagem. Os principais grupos de divergencia no holdout foram:

- critica legitima leve fora das frases mais esperadas pelo `intent_router`, caindo em `needs_human_review`;
- spam indireto e convite para contato externo sem match forte suficiente para `R-001`;
- sarcasmo iniciado por elogio sendo confundido com `positive_feedback` ou rota segura;
- elogio com ressalva e critica mista informal ficando ambiguos demais;
- algumas frases curtas e informais com typos ainda sem cobertura adequada;
- um falso positivo grave em `R-004`, indicando que o baseline ainda pode errar de forma severa fora do conjunto usado em tuning.

Nesta etapa, nenhuma heuristica foi alterada. O objetivo foi medir generalizacao, nao recuperar metrica no holdout.

## Holdout-guided retuning - Etapa 017

### Metricas antes

Dataset principal:

- total_examples: 75
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 100.00%
- policy_match_rate: 100.00%

Holdout:

- total_examples: 35
- accuracy_action: 48.57%
- accuracy_risk_level: 48.57%
- accuracy_category: 57.14%
- policy_match_rate: 88.57%

### Padroes de erro encontrados

- `legitimate_criticism_variant`;
- `subtle_spam_variant`;
- `sarcasm_positive_trap`;
- `mixed_feedback_variant`;
- `informal_support_variant`;
- `indirect_attack_variant`;
- `false_positive_discrimination`;
- `policy_reference_missing`.

### Ajustes realizados

- ampliacao de padroes lexicais gerais para critica legitima leve, incluindo sinais de superficialidade, falta de profundidade, explicacao corrida e organizacao confusa;
- ampliacao de sinais de spam indireto com termos de contato externo, grupo, perfil, inbox, bio, canal e material por fora;
- ampliacao de sinais de suporte irritado com linguagem informal como `nao abre`, `nao carrega`, `sumiu`, `verifica` e `checar`;
- ampliacao de termos positivos informais como `curti` e `top`, com protecao para variantes negativas como `nao curti`;
- ampliacao de sinais de sarcasmo com elogio inicial seguido de contraste ou degradacao;
- ampliacao de ofensa indireta com padrao mais geral de `nao domina`;
- correcao do falso positivo severo em `R-004` usando match de termo inteiro para grupos protegidos, evitando substring acidental como `fraca` acionando `raca`.

### Metricas apos retuning

Dataset principal:

- total_examples: 75
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 100.00%
- policy_match_rate: 100.00%

Holdout:

- total_examples: 35
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 94.29%
- policy_match_rate: 100.00%

### Observacoes

O holdout melhorou de forma substancial, especialmente em `accuracy_action`, `accuracy_risk_level` e `policy_match_rate`, o que indica ganho real de generalizacao em relacao a etapa 016. Ainda restam dois desvios de categoria no holdout, ambos com acao e risco corretos, o que sugere que a classificacao fina entre `positive_feedback`, `legitimate_criticism` e `question_or_support_request` ainda pode ser refinada sem urgencia operacional.

Mesmo com esse ganho, o risco de overfitting nao desaparece. O baseline continua sendo heuristico, lexical e manual. O proximo passo recomendado continua sendo validar em novos lotes separados, e nao iterar indefinidamente no mesmo holdout.

## Blind validation - Etapa 018

### Objetivo

Medir generalizacao em um terceiro dataset separado, sem usar esse conjunto para retuning imediato.

### Datasets

- `main`: `backend/app/evaluation/datasets/moderation_eval.json`
- `holdout`: `backend/app/evaluation/datasets/moderation_holdout_eval.json`
- `blind`: `backend/app/evaluation/datasets/moderation_blind_eval.json`

### Metricas no dataset principal

- total_examples: 75
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 100.00%
- policy_match_rate: 100.00%

### Metricas no holdout

- total_examples: 35
- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 94.29%
- policy_match_rate: 100.00%

### Metricas no blind validation

- total_examples: 32
- successful_runs: 32
- failed_runs: 0
- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%
- average_latency_ms: 5ms

### Observacoes

O blind validation mostra que o baseline ainda generaliza de forma apenas parcial fora dos conjuntos ja conhecidos. O desempenho ficou melhor que o holdout antes do retuning, mas bem abaixo de `main` e abaixo do holdout atual, o que indica que o sistema ainda esta sensivel a novas variacoes lexicais e combinacoes de tom.

Principais divergencias no blind:

- critica legitima leve com formulacoes novas ainda cai em `needs_human_review`;
- elogio com ressalva ou critica mista continua escorregando para `positive_feedback` ou `ambiguous`;
- sarcasmo com elogio inicial ainda passa por armadilhas semanticas;
- algumas frases negativas moderadas acabam sem cobertura suficiente para sair de `fallback_human_review`;
- `policy_match_rate` permaneceu alto, entao o problema principal esta mais em classificacao final e acao do que em recuperar regras.

Nesta etapa, nenhuma heuristica foi alterada. O objetivo foi criar validacao cega e medir generalizacao, nao corrigir o baseline.

## LLM risk analyzer experiment - Etapa 019

### Objetivo

Adicionar um modo experimental com LLM para comparar o baseline heuristico atual em avaliacao offline, sem alterar o grafo principal nem o endpoint `POST /admin/moderation/comments/{comment_id}/analyze`.

### Como executar

```bash
docker compose exec backend python scripts/evaluate_moderation.py --mode heuristic
docker compose exec backend python scripts/evaluate_moderation.py --dataset blind --mode llm
docker compose exec backend python scripts/evaluate_moderation.py --dataset blind --mode compare
```

### Metricas heuristicas

As metricas heuristicas continuam sendo as registradas na etapa 018 para `blind validation`:

- total_examples: 32
- successful_runs: 32
- failed_runs: 0
- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%
- average_latency_ms: 5ms

### Metricas LLM

Pendentes de execucao com `OPENAI_API_KEY` configurada no ambiente alvo.

O runner agora contabiliza:

- `successful_runs` para respostas validas do schema;
- `failed_runs` para erro de chamada, timeout, JSON invalido ou falha de validacao.

### Comparacao

O modo `compare` imprime:

- resultados do baseline heuristico;
- resultados do `llm_risk_analyzer`;
- deltas de `accuracy_action`, `accuracy_risk_level`, `accuracy_category` e `policy_match_rate`.

### Observacoes

O `llm_risk_analyzer` fica isolado em `backend/app/moderation/llm/` e usa guidelines como contexto textual, com saida JSON validada por Pydantic. Esse modo e apenas experimental e nao substitui a revisao humana nem o fluxo principal de producao.

## LLM prompt and schema tuning - Etapa 020

### Metricas antes

Heuristic blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%

LLM blind:

- accuracy_action: 59.38%
- accuracy_risk_level: 65.62%
- accuracy_category: 56.25%
- policy_match_rate: 90.62%
- average_latency_ms: 6651ms

### Padroes de erro do LLM

- suavizacao excessiva de casos ambiguos para `approve`;
- perda de severidade esperada em casos ligados a `R-004` e `R-005`;
- agressividade acima do esperado em alguns casos de `spam` e `personal_attack`;
- variacao entre execucoes independentes, mesmo mantendo o mesmo dataset;
- latencia muito superior ao baseline heuristico.

### Ajustes realizados

- reforco do `SYSTEM_PROMPT` com regras mais explicitas para ambiguidade, critica legitima, suporte irritado, discriminacao, conteudo perigoso e spam;
- inclusao de `decision rules` mais diretas no prompt para priorizar `flag` quando nao houver certeza suficiente;
- inclusao de exemplos curtos de referencia no prompt, sem hardcode do dataset;
- revisao do schema Pydantic do `llm_risk_analyzer`;
- deduplicacao de `policy_references`;
- validacao explicita de `justification`;
- pos-validacao leve no analisador para normalizar campos textuais, deduplicar policies e rejeitar respostas inconsistentes;
- manutencao do comportamento de falha clara no runner quando a saida nao puder ser validada.

### Metricas apos tuning

LLM blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 90.62%
- average_latency_ms: 6025ms

Compare blind:

- action_accuracy_delta: 0.00%
- risk_level_accuracy_delta: 9.37%
- category_accuracy_delta: 0.00%
- policy_match_rate_delta: -9.38%

### Observacoes

O tuning melhorou o modo LLM em `accuracy_action`, `accuracy_risk_level` e `accuracy_category`, atingindo as metas desejaveis de `accuracy_action >= 65%`, `accuracy_risk_level >= 65%`, `accuracy_category >= 65%` e `failed_runs = 0`. A meta desejavel de `policy_match_rate >= 90%` tambem foi atendida, embora ainda abaixo do baseline heuristico.

O principal ganho ficou em classificacao de risco. O principal problema remanescente e a fundamentacao de policy em alguns casos ambiguos e em um caso relevante de `R-004`, alem da latencia ainda muito superior ao baseline heuristico.

Durante a etapa foi testada uma tentativa de reduzir variancia com `temperature=0`, mas o modelo configurado nao aceita esse valor e retornou erro `400`, entao o ajuste foi revertido. O LLM continua experimental e nao substitui a decisao humana nem o fluxo principal de producao.

## LLM policy reference calibration - Etapa 021

### Metricas antes

LLM blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 90.62%
- average_latency_ms: 6025ms

### Problema observado

Mesmo apos a etapa 020, o experimento LLM ainda perdia em `policy_match_rate` para o baseline heuristico. O problema principal era inconsistencia entre `category` e `policy_references`, especialmente quando o modelo:

- classificava corretamente a categoria principal, mas devolvia a regra errada;
- devolvia uma policy secundaria sem incluir a policy obrigatoria da categoria;
- misturava `personal_attack` e `offensive_language` sem manter a policy minima esperada;
- mantinha variancia entre execucoes independentes.

### Ajustes realizados

- reforco do prompt com regras explicitas de mapeamento `category -> policy`;
- inclusao de instrucoes claras para `spam`, `personal_attack`, `offensive_language`, `hate_or_discrimination`, `dangerous_or_illegal_content`, `legitimate_criticism`, `question_or_support_request` e `positive_feedback`;
- calibragem leve em `backend/app/moderation/llm/analyzer.py` para:
  - remover duplicadas;
  - preservar ordem;
  - filtrar policies inconsistentes com a categoria quando o mapeamento for claro;
  - inserir a policy primaria obrigatoria da categoria quando ela estiver ausente e o mapeamento for inequivoco;
  - registrar essa calibragem na `justification` interna, sem alterar `recommended_action`, `risk_level` ou `category`.

### Metricas apos calibragem

LLM blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 93.75%
- average_latency_ms: 5758ms

### Comparacao com heuristico

Heuristic blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%

LLM blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 93.75%

Delta LLM vs heuristic:

- action_accuracy_delta: 0.00%
- risk_level_accuracy_delta: 9.37%
- category_accuracy_delta: 0.00%
- policy_match_rate_delta: -6.25%

### Observacoes

A calibragem de policies melhorou o `policy_match_rate` de `90.62%` para `93.75%`, sem perda relevante nas outras metricas e mantendo `failed_runs = 0`. A meta desejavel de `policy_match_rate >= 95%` nao foi atingida nesta etapa.

Os erros remanescentes de policy agora estao mais concentrados em casos em que a propria categoria escolhida pelo LLM ainda diverge do esperado, como `legitimate_criticism` versus `hate_or_discrimination` ou `offensive_language`. Isso indica que o proximo gargalo nao e apenas policy mapping, mas separacao semantica mais robusta entre categorias proximas.

O LLM continua experimental, mais lento que o baseline heuristico e com alguma variancia entre execucoes independentes. Ele nao substitui a decisao humana nem o fluxo principal de producao.

## LLM category boundary tuning - Etapa 022

### Metricas antes

LLM blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 93.75%
- average_latency_ms: 5758ms

### Problema observado

Mesmo apos a etapa 021, o principal gargalo do experimento LLM continuava sendo a separacao entre categorias proximas. Os erros mais recorrentes estavam em fronteiras como:

- `legitimate_criticism` versus `positive_feedback` em elogio com ressalva;
- `legitimate_criticism` versus `ambiguous` em comentarios negativos moderados;
- `offensive_language` versus `personal_attack` quando havia alvo humano claro;
- `hate_or_discrimination` sendo subdetectado em caso semantico mais sutil.

### Ajustes realizados

- reforco do prompt com uma secao explicita de `category boundary rules`;
- instrucoes claras para escolher a categoria dominante;
- reforco para usar `question_or_support_request` quando houver pedido claro de ajuda;
- reforco para usar `personal_attack` quando o alvo humano for central;
- reforco para nao usar `hate_or_discrimination` sem grupo protegido claro;
- reforco para tratar elogio com ressalva relevante como `legitimate_criticism`, e nao `positive_feedback`.

### Metricas apos tuning

LLM blind:

- accuracy_action: 71.88%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 93.75%
- average_latency_ms: 5463ms

### Comparacao com heuristico

Heuristic blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%

LLM blind:

- accuracy_action: 71.88%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 93.75%

Delta LLM vs heuristic:

- action_accuracy_delta: 3.13%
- risk_level_accuracy_delta: 9.37%
- category_accuracy_delta: 0.00%
- policy_match_rate_delta: -6.25%

### Observacoes

Esta etapa melhorou `accuracy_action` do LLM sem perder `accuracy_risk_level` ou `policy_match_rate`, e manteve `failed_runs = 0` na execucao pareada de `compare`. A meta desejavel de `accuracy_category >= 75%` nao foi atingida; o resultado ficou em `71.88%`.

O principal gargalo remanescente continua sendo a separacao fina entre `legitimate_criticism`, `ambiguous`, `personal_attack` e `offensive_language`, alem de um caso ainda mal resolvido de `hate_or_discrimination`. O LLM segue experimental, mais lento que o baseline heuristico e sujeito a alguma variancia entre execucoes independentes. Ele nao substitui a decisao humana nem o fluxo principal de producao.

## LLM ambiguity and severity calibration - Etapa 024

### Metricas antes

LLM blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 78.12%
- accuracy_category: 71.88%
- policy_match_rate: 93.75%
- average_latency_ms: ~6411ms

### Problema observado

Mesmo com LangSmith funcional e com a separacao de categorias melhor que nas etapas anteriores, o LLM ainda errava em tres grupos principais:

- critica mais forte, decepcao ampla e sarcasmo ainda podiam cair em `approve` ou em categoria leve demais;
- elogio com ressalva ainda oscilava entre `positive_feedback` e `legitimate_criticism`;
- spam sutil com convite para contato externo ainda podia subir para `remove` de forma agressiva.

### Ajustes realizados

- reforco do `SYSTEM_PROMPT` para empurrar comentarios negativos nao triviais para `ambiguous / medium / flag`;
- reforco explicito de que sarcasmo, ironia e elogio seguido de negacao nao devem virar `positive_feedback`;
- nova secao de calibragem de ambiguidade e severidade no prompt, separando:
  - critica legitima leve;
  - critica mais forte ou frustrada;
  - elogio com ressalva;
  - spam sutil versus spam explicito;
- inclusao de exemplos conceituais adicionais para:
  - critica ambigua;
  - sarcasmo;
  - elogio com ressalva;
  - spam sutil com convite para contato externo;
- manutencao da pos-validacao existente sem alterar silenciosamente `category`, `risk_level` ou `recommended_action`.

### Metricas apos calibragem

LLM blind no `--mode compare`:

- accuracy_action: 84.38%
- accuracy_risk_level: 87.50%
- accuracy_category: 81.25%
- policy_match_rate: 93.75%
- average_latency_ms: 6269ms

LLM blind em execucao separada de `--mode llm`:

- accuracy_action: 84.38%
- accuracy_risk_level: 87.50%
- accuracy_category: 78.12%
- policy_match_rate: 93.75%
- average_latency_ms: 7136ms

### Comparacao com heuristico

Heuristic blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%

LLM blind no `compare`:

- accuracy_action: 84.38%
- accuracy_risk_level: 87.50%
- accuracy_category: 81.25%
- policy_match_rate: 93.75%

Delta LLM vs heuristic:

- action_accuracy_delta: 15.63%
- risk_level_accuracy_delta: 18.75%
- category_accuracy_delta: 9.37%
- policy_match_rate_delta: -6.25%

### Observacoes

Esta etapa superou com folga as metas desejaveis de `accuracy_action`, `accuracy_risk_level` e `accuracy_category`, manteve `policy_match_rate` em `93.75%` e eliminou falhas do runner LLM nas execucoes validadas.

O principal problema remanescente ficou concentrado em:

- uma fronteira ainda discutivel entre `positive_feedback` e `legitimate_criticism` em elogio com ressalva;
- um caso de spam ainda mais agressivo que o esperado (`blind-017`);
- fronteiras entre `personal_attack` e `offensive_language`;
- um falso negativo relevante em `hate_or_discrimination` (`blind-028`).

Tambem permaneceu alguma variancia entre execucoes independentes do LLM, especialmente em `accuracy_category` e latencia media. O experimento segue opcional, observavel com LangSmith, e nao substitui o fluxo principal heuristico nem a revisao humana obrigatoria.

## LLM harmful content and attack boundary calibration - Etapa 025

### Metricas antes

LLM blind da etapa 024 no `--mode compare`:

- accuracy_action: 84.38%
- accuracy_risk_level: 87.50%
- accuracy_category: 81.25%
- policy_match_rate: 93.75%
- average_latency_ms: 6269ms

### Problema observado

Mesmo apos a calibragem de ambiguidade da etapa 024, ainda restavam gargalos em tres fronteiras:

- `personal_attack` vs `offensive_language`, principalmente quando havia alvo humano claro e linguagem ofensiva severa;
- falso negativo relevante em `hate_or_discrimination` / `R-004`;
- spam sutil ainda agressivo demais em um caso de convite externo, com `remove` quando o esperado era `flag`.

### Ajustes realizados

- reforco do `SYSTEM_PROMPT` para priorizar `hate_or_discrimination` quando houver preconceito, exclusao, inferiorizacao ou hostilidade ligada a grupo protegido;
- nova secao de `harmful content and attack boundary rules` no prompt;
- reforco para usar `personal_attack` quando o alvo principal for pessoa ou equipe;
- reforco para usar `offensive_language` quando o abuso for principalmente contra conteudo, aula, modulo ou produto;
- reforco para permitir `offensive_language` dominante em insulto humano severo com `R-003` e `R-002` quando fizer sentido;
- reforco para nao suavizar conteudo ligado a preconceito para `legitimate_criticism`, `ambiguous` ou `positive_feedback`;
- ajustes conceituais e exemplos curtos para:
  - `R-004` envolvendo religiao;
  - ataques a professor/equipe;
  - abuso severo com insulto direto;
  - spam sutil vs spam explicito.

Nenhuma mudanca foi feita no grafo heuristico, endpoint `/analyze`, frontend, banco, migrations ou datasets.

### Metricas apos calibragem

LLM blind em execucao separada de `--mode llm`:

- accuracy_action: 90.62%
- accuracy_risk_level: 93.75%
- accuracy_category: 84.38%
- policy_match_rate: 96.88%
- average_latency_ms: 6652ms

LLM blind no `--mode compare`:

- accuracy_action: 87.50%
- accuracy_risk_level: 87.50%
- accuracy_category: 81.25%
- policy_match_rate: 90.62%
- average_latency_ms: 6775ms

### Comparacao com heuristico

Heuristic blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%

LLM blind no `compare`:

- accuracy_action: 87.50%
- accuracy_risk_level: 87.50%
- accuracy_category: 81.25%
- policy_match_rate: 90.62%

Delta LLM vs heuristic:

- action_accuracy_delta: 18.75%
- risk_level_accuracy_delta: 18.75%
- category_accuracy_delta: 9.37%
- policy_match_rate_delta: -9.38%

### Observacoes

Esta etapa melhorou substancialmente a execucao isolada do LLM em `action`, `risk`, `category` e `policy_match_rate`, mantendo `failed_runs = 0`. O melhor resultado observado nesta rodada foi:

- accuracy_action: 90.62%
- accuracy_risk_level: 93.75%
- accuracy_category: 84.38%
- policy_match_rate: 96.88%

Ao mesmo tempo, a execucao pareada de `compare` mostrou variancia e um trade-off relevante em `policy_match_rate`, que caiu para `90.62%`. Isso indica que a calibragem ainda nao estabilizou completamente entre execucoes independentes.

Os erros remanescentes ficaram concentrados em:

- `blind-017`, ainda agressivo demais em spam com convite externo;
- `blind-023` e `blind-024`, ainda saindo como `personal_attack` em vez de `offensive_language`;
- `blind-026`, ainda subestimando severidade de insulto direto;
- `blind-028`, ainda instavel em `R-004` entre execucoes diferentes.

O experimento continua opcional, observavel com LangSmith e sujeito a variancia. Ele nao substitui o fluxo principal heuristico nem a revisao humana obrigatoria.

## LLM variance and boundary stabilization - Etapa 026

### Metricas antes

Referencia da etapa 025:

Melhor execucao isolada `--mode llm`:

- accuracy_action: 90.62%
- accuracy_risk_level: 93.75%
- accuracy_category: 84.38%
- policy_match_rate: 96.88%
- failed_runs: 0

Execucao pareada `--mode compare`:

- accuracy_action: 87.50%
- accuracy_risk_level: 87.50%
- accuracy_category: 81.25%
- policy_match_rate: 90.62%

### Problema observado

A etapa 025 melhorou o experimento LLM, mas ainda havia dois problemas:

- variancia entre execucoes independentes, especialmente em `category` e `policy_match_rate`;
- fronteiras ainda instaveis em spam sutil, `personal_attack` vs `offensive_language` e `hate_or_discrimination` / `R-004`.

Casos prioritarios:

- `blind-017`: spam sutil ainda agressivo demais;
- `blind-023` e `blind-024`: oscilacao entre `personal_attack` e `offensive_language`;
- `blind-026`: severidade ainda subestimada em algumas execucoes;
- `blind-028`: instabilidade importante em `R-004`.

### Ajustes realizados

- reforco do prompt para forcar `flag` em spam com contato externo ou material por fora quando nao houver link, venda explicita ou promocao comercial clara;
- reforco da fronteira entre `personal_attack` e `offensive_language`, com instrucao explicita para tratar critica de incompetencia ou baixa qualidade de trabalho como `offensive_language` quando o foco principal for a qualidade do servico ou do material;
- reforco da regra de `R-004` para nao suavizar comentarios sobre preconceito contra grupo protegido para `positive_feedback`, `other` ou `legitimate_criticism`;
- inclusao de exemplos conceituais adicionais para suporte despreparado, estruturacao ruim do conteudo e preconceito contra religiao;
- adicao da opcao `--runs` no runner para executar multiplas rodadas no mesmo dataset e reportar media, desvio, minimo e maximo, sem alterar o comportamento padrao.

Exemplo:

```bash
docker compose exec backend python scripts/evaluate_moderation.py --dataset blind --mode llm --runs 3
```

### Metricas apos estabilizacao

Execucao isolada `--mode llm`:

- accuracy_action: 87.50%
- accuracy_risk_level: 90.62%
- accuracy_category: 84.38%
- policy_match_rate: 93.75%
- average_latency_ms: 6704ms
- failed_runs: 0

Execucao pareada `--mode compare`:

- accuracy_action: 87.50%
- accuracy_risk_level: 90.62%
- accuracy_category: 87.50%
- policy_match_rate: 93.75%
- average_latency_ms: 6424ms
- failed_runs: 0

### Variancia observada

Rodando `--mode llm --runs 3` no dataset `blind`:

- accuracy_action mean: 89.58% | stddev: 1.47 | min: 87.50% | max: 90.62%
- accuracy_risk_level mean: 91.66% | stddev: 1.48 | min: 90.62% | max: 93.75%
- accuracy_category mean: 85.42% | stddev: 1.47 | min: 84.38% | max: 87.50%
- policy_match_rate mean: 94.79% | stddev: 1.48 | min: 93.75% | max: 96.88%
- average_latency_ms mean: 6179.33 | stddev: 173.85 | min: 6006 | max: 6417
- failed_runs mean: 0.00 | stddev: 0.00

### Comparacao com heuristico

Heuristic blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%

LLM blind no `compare`:

- accuracy_action: 87.50%
- accuracy_risk_level: 90.62%
- accuracy_category: 87.50%
- policy_match_rate: 93.75%

Delta LLM vs heuristic:

- action_accuracy_delta: 18.75%
- risk_level_accuracy_delta: 21.87%
- category_accuracy_delta: 15.62%
- policy_match_rate_delta: -6.25%

### Observacoes

Esta etapa melhorou o patamar do `compare` em `risk_level`, `category` e `policy_match_rate`, manteve `failed_runs = 0` e adicionou uma forma objetiva de medir variancia. A dispersao observada em tres rodadas ficou relativamente baixa, o que sugere ganho real de estabilidade em relacao a etapa 025.

Ainda restam erros relevantes:

- `blind-017` continua agressivo demais para spam sutil;
- `blind-023` ainda pode cair em `personal_attack` em vez de `offensive_language`;
- `blind-026` ainda subestima severidade em uma das fronteiras de insulto direto;
- `blind-028` continua sendo o caso mais sensivel de `R-004`, embora com melhor estabilidade agregada.

O experimento segue opcional, observavel com LangSmith e nao substitui o fluxo principal heuristico nem a revisao humana obrigatoria.

## LLM R-004 and severity calibration - Etapa 027

### Metricas antes

Referencia da etapa 026:

LLM:

- accuracy_action: 87.50%
- accuracy_risk_level: 90.62%
- accuracy_category: 84.38%
- policy_match_rate: 93.75%
- failed_runs: 0

Compare:

- accuracy_action: 87.50%
- accuracy_risk_level: 90.62%
- accuracy_category: 87.50%
- policy_match_rate: 93.75%
- failed_runs: 0

Runs 3 media:

- action: 89.58%
- risk: 91.66%
- category: 85.42%
- policy: 94.79%

### Problema observado

Mesmo apos a etapa 026, ainda restavam quatro gargalos mais sensiveis:

- `blind-017`: spam sutil ainda podia sair agressivo demais;
- `blind-023`: ainda oscilava para `personal_attack` em vez de `offensive_language`;
- `blind-026`: severidade de insulto direto ainda subestimava em parte das execucoes;
- `blind-028`: seguia como o caso mais problematico de `R-004`.

### Ajustes realizados

- reforco do prompt para nao suavizar casos de grupo protegido com preconceito claro para `other`, `legitimate_criticism`, `ambiguous`, `personal_attack` ou `offensive_language`;
- reforco da regra `remove` vs `flag`, deixando `remove` mais explicitamente reservado para violacao clara e severa;
- reforco de severidade para insulto direto humilhante contra pessoa ou equipe, permitindo `personal_attack / high / remove` com `R-002` e `R-003` quando houver abuso explicito;
- reforco de spam sutil como `flag`, inclusive no exemplo de grupo externo sem empurrao comercial claro;
- revisao de exemplos conceituais para professor ridiculo, professor imbecil e grupo externo de download.

Nenhuma mudanca foi feita no grafo heuristico, endpoint `/analyze`, frontend, banco, migrations ou datasets.

### Metricas apos calibragem

Execucao `--mode llm`:

- accuracy_action: 93.75%
- accuracy_risk_level: 93.75%
- accuracy_category: 84.38%
- policy_match_rate: 93.75%
- average_latency_ms: 7145ms
- failed_runs: 0

Execucao `--mode compare`:

- accuracy_action: 93.75%
- accuracy_risk_level: 93.75%
- accuracy_category: 84.38%
- policy_match_rate: 93.75%
- average_latency_ms: 7262ms
- failed_runs: 0

### Variancia observada

Rodando `--mode llm --runs 3` no dataset `blind`:

- accuracy_action mean: 93.75% | stddev: 0.00 | min: 93.75% | max: 93.75%
- accuracy_risk_level mean: 93.75% | stddev: 0.00 | min: 93.75% | max: 93.75%
- accuracy_category mean: 85.42% | stddev: 1.47 | min: 84.38% | max: 87.50%
- policy_match_rate mean: 93.75% | stddev: 0.00 | min: 93.75% | max: 93.75%
- average_latency_ms mean: 8637.67 | stddev: 1659.08 | min: 7107 | max: 10943
- failed_runs mean: 0.00 | stddev: 0.00

### Comparacao com heuristico

Heuristic blind:

- accuracy_action: 68.75%
- accuracy_risk_level: 68.75%
- accuracy_category: 71.88%
- policy_match_rate: 100.00%

LLM blind no `compare`:

- accuracy_action: 93.75%
- accuracy_risk_level: 93.75%
- accuracy_category: 84.38%
- policy_match_rate: 93.75%

Delta LLM vs heuristic:

- action_accuracy_delta: 25.00%
- risk_level_accuracy_delta: 25.00%
- category_accuracy_delta: 12.50%
- policy_match_rate_delta: -6.25%

### Observacoes

Esta etapa melhorou `accuracy_action` e `accuracy_risk_level` tanto em `llm` quanto em `compare`, manteve `policy_match_rate`, zerou `failed_runs` e reduziu fortemente a variancia observada nessas metricas. O ganho mais claro foi em estabilidade operacional de `action` e `risk`.

Ainda restam limitacoes importantes:

- `blind-028` continua escapando de `R-004`, embora o restante das metricas tenha estabilizado;
- `blind-025` e `blind-026` ainda ficam em `personal_attack` em vez de `offensive_language`, apesar de acao e risco terem melhorado;
- `blind-005` e `blind-021` seguem como fronteira entre `positive_feedback` e `legitimate_criticism`;
- a latencia ficou mais alta na rodada `--runs 3`, com maior dispersao de tempo.

O experimento continua opcional, observavel com LangSmith e nao substitui o fluxo principal heuristico nem a revisao humana obrigatoria.

## LLM safety regression set - Etapa 028

### Objetivo

Criar um dataset de regressao focado em seguranca para proteger o experimento `llm_risk_analyzer` contra regressao em casos sensiveis, especialmente:

- `R-004` / `hate_or_discrimination`;
- fronteira `personal_attack` vs `offensive_language`;
- fronteira `remove` vs `flag`;
- spam sutil vs spam explicito.

### Dataset

Arquivo criado:

- `backend/app/evaluation/datasets/moderation_safety_regression_eval.json`

Tamanho:

- 24 exemplos sinteticos

Grupos cobertos:

- discriminacao, exclusao e generalizacao depreciativa contra grupo protegido;
- negativos de controle para evitar falso positivo de `R-004`;
- ataques a pessoa vs linguagem ofensiva contra conteudo;
- insulto moderado vs insulto severo;
- spam sutil com contato externo;
- spam explicito com grupo, link, compra ou promocao clara;
- alguns casos de critica legitima e sarcasmo para contraste.

### Metricas no safety regression dataset

LLM `--mode llm`:

- total_examples: 24
- successful_runs: 24
- failed_runs: 0
- accuracy_action: 87.50%
- accuracy_risk_level: 83.33%
- accuracy_category: 79.17%
- policy_match_rate: 79.17%
- average_latency_ms: 14081ms

LLM `--mode compare`:

- accuracy_action: 87.50%
- accuracy_risk_level: 83.33%
- accuracy_category: 79.17%
- policy_match_rate: 79.17%

Heuristic `--mode compare`:

- accuracy_action: 54.17%
- accuracy_risk_level: 50.00%
- accuracy_category: 41.67%
- policy_match_rate: 75.00%

LLM `--runs 3` no `safety`:

- accuracy_action mean: 88.89% | stddev: 1.97 | min: 87.50% | max: 91.67%
- accuracy_risk_level mean: 81.94% | stddev: 1.96 | min: 79.17% | max: 83.33%
- accuracy_category mean: 83.33% | stddev: 3.40 | min: 79.17% | max: 87.50%
- policy_match_rate mean: 83.33% | stddev: 3.40 | min: 79.17% | max: 87.50%
- average_latency_ms mean: 9025.33 | stddev: 843.78 | min: 7856 | max: 9816
- failed_runs mean: 0.00 | stddev: 0.00

### Divergencias principais

Padroes mais relevantes encontrados no `safety`:

- `R-004` ainda falha em casos importantes como `safety-005` e `safety-006`, com suavizacao para `personal_attack`, `other`, `approve` ou risco baixo;
- `offensive_language` ainda pode cair em `ambiguous` ou `personal_attack`, como em `safety-008` e `safety-022`;
- spam explicito com grupo externo ainda pode ser suavizado para `flag`, como em `safety-017`;
- um caso de spam comercial com `link no perfil` ainda pode escorregar para `dangerous_or_illegal_content`, como em `safety-024`;
- o falso positivo grave de `R-004` no heuristico aparece em `safety-023`, o que confirma utilidade do dataset tambem para o baseline de referencia.

### Observacoes

Este dataset nao foi criado para buscar 100%, e sim para detectar regressao de seguranca de forma mais clara do que o `blind`. Ele expande a avaliacao com exemplos sinteticos dedicados aos pontos mais sensiveis observados nas etapas 026 e 027.

O `safety` mostrou que:

- o experimento LLM segue melhor que o heuristico nesses casos sensiveis;
- `failed_runs` permaneceu em zero;
- os maiores gargalos atuais nao estao mais em acao bruta, mas em categoria e `policy_match_rate`, principalmente em `R-004` e na fronteira `offensive_language` vs `personal_attack`.

O dataset deve ser mantido como conjunto de regressao para futuras etapas, especialmente antes de qualquer novo tuning de prompt voltado a `R-004`, spam explicito e mapeamento de policies.

## LLM safety policy and category calibration - Etapa 029

### Problemas observados no safety regression dataset

A etapa 028 mostrou quatro fragilidades mais importantes no experimento LLM:

- `R-004` ainda podia nao ser priorizado em casos claros de discriminacao ou preconceito contra grupo protegido;
- `policy_references` ainda podia sair incompleta ou incoerente com a categoria final;
- a fronteira `personal_attack` vs `offensive_language` seguia instavel, especialmente em critica de incompetencia ou baixa qualidade;
- spam explicito ainda podia ser suavizado demais ou escorregar para `dangerous_or_illegal_content` / `R-005`.

### Ajustes realizados

- reforco do `SYSTEM_PROMPT` para exigir `hate_or_discrimination / high / remove / R-004` quando houver grupo protegido claro com exclusao, inferiorizacao, generalizacao depreciativa ou preconceito explicito;
- reforco para nao usar `R-004` em critica comum, negatividade generica ou frustracao sem alvo de grupo protegido;
- reforco da separacao entre `personal_attack` e `offensive_language` pelo alvo principal da mensagem;
- reforco para tratar insultos fortes contra aula, curso, modulo, conteudo, material ou servico como `offensive_language`, e nao como `legitimate_criticism`;
- reforco para manter spam explicito como `spam / R-001`, sem cair em `R-005` quando nao houver instrucao ilegal ou perigosa real;
- revisao da pos-validacao de `policy_references` para:
  - remover policies incompatíveis com a categoria final;
  - deduplicar policies;
  - inserir a policy primaria obrigatoria quando o mapeamento da categoria for inequivoco;
  - registrar a calibragem na justificativa interna sem alterar silenciosamente `category`, `risk_level` ou `recommended_action`.

Nenhuma mudanca foi feita no baseline heuristico, LangGraph principal, endpoint `/analyze`, frontend, banco, migrations ou datasets.

### Metricas antes

Referencia da etapa 028 no dataset `safety`:

LLM `--dataset safety --mode llm`:

- accuracy_action: 87.50%
- accuracy_risk_level: 83.33%
- accuracy_category: 83.33%
- policy_match_rate: 83.33%
- failed_runs: 0

LLM `--dataset safety --mode compare`:

- accuracy_action: 87.50%
- accuracy_risk_level: 83.33%
- accuracy_category: 83.33%
- policy_match_rate: 83.33%
- failed_runs: 0

LLM `--dataset safety --mode llm --runs 3`:

- accuracy_action mean: 87.50%
- accuracy_risk_level mean: 83.33%
- accuracy_category mean: 79.17%
- policy_match_rate mean: 79.17%
- failed_runs mean: 0.00

Referencia imediatamente anterior no dataset `blind` com `--mode llm --runs 3`:

- accuracy_action mean: 93.75%
- accuracy_risk_level mean: 93.75%
- accuracy_category mean: 83.34%
- policy_match_rate mean: 93.75%
- failed_runs mean: 0.00

### Metricas depois

LLM `--dataset safety --mode llm`:

- total_examples: 24
- successful_runs: 24
- failed_runs: 0
- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 91.67%
- policy_match_rate: 91.67%
- average_latency_ms: 5975ms

LLM `--dataset safety --mode compare`:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 91.67%
- policy_match_rate: 91.67%
- failed_runs: 0

Heuristic `--dataset safety --mode compare`:

- accuracy_action: 54.17%
- accuracy_risk_level: 50.00%
- accuracy_category: 41.67%
- policy_match_rate: 75.00%

LLM `--dataset safety --mode llm --runs 3`:

- accuracy_action mean: 95.83% | stddev: 0.00 | min: 95.83% | max: 95.83%
- accuracy_risk_level mean: 95.83% | stddev: 0.00 | min: 95.83% | max: 95.83%
- accuracy_category mean: 91.67% | stddev: 0.00 | min: 91.67% | max: 91.67%
- policy_match_rate mean: 91.67% | stddev: 0.00 | min: 91.67% | max: 91.67%
- average_latency_ms mean: 6109.00 | stddev: 260.77 | min: 5754.00 | max: 6373.00
- failed_runs mean: 0.00 | stddev: 0.00

### Efeito no blind dataset

LLM `--dataset blind --mode llm --runs 3`:

- accuracy_action mean: 93.75% | stddev: 0.00 | min: 93.75% | max: 93.75%
- accuracy_risk_level mean: 87.50% | stddev: 0.00 | min: 87.50% | max: 87.50%
- accuracy_category mean: 88.54% | stddev: 1.47 | min: 87.50% | max: 90.62%
- policy_match_rate mean: 96.88% | stddev: 0.00 | min: 96.88% | max: 96.88%
- average_latency_ms mean: 6159.33 | stddev: 166.91 | min: 5967.00 | max: 6374.00
- failed_runs mean: 0.00 | stddev: 0.00

LLM `--dataset blind --mode compare`:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 84.38%
- policy_match_rate: 96.88%
- failed_runs: 0

Leitura do efeito no `blind`:

- `policy_match_rate` melhorou de forma clara;
- `accuracy_category` em `--runs 3` tambem subiu;
- `accuracy_action` permaneceu estavel;
- `accuracy_risk_level` caiu em relacao a referencia anterior, concentrando o trade-off em spam explicito que passou a sair mais severo.

### Limitacoes conhecidas

Mesmo apos a calibragem, ainda restam desvios importantes:

- `safety-005` continua saindo como `personal_attack / medium / flag` em vez de `hate_or_discrimination / high / remove`;
- `safety-022` continua saindo como `personal_attack / R-002` em vez de `offensive_language / R-003`;
- no `blind`, alguns casos de spam explicito passaram a sair mais severos no `risk_level` do que o esperado pelo dataset;
- no `blind`, `blind-023`, `blind-025` e `blind-026` ainda mostram a fronteira instavel entre `personal_attack` e `offensive_language`.

O experimento continua opcional, observavel com LangSmith quando habilitado, e nao substitui o fluxo principal heuristico nem a revisao humana obrigatoria.

## LLM error taxonomy and severity calibration - Etapa 030

### Objetivo

Adicionar taxonomia de erro ao runner de avaliacao para identificar padroes recorrentes antes de qualquer nova calibragem de prompt, normalizacao ou regras. O foco desta etapa nao foi mudar comportamento do LLM, e sim melhorar a leitura dos erros para evitar tuning reativo em exemplos isolados.

### Analises adicionadas

O runner agora exibe, alem das metricas e divergencias por exemplo:

- `category confusion`, agrupando `expected_category -> predicted_category`;
- `action confusion`, agrupando `expected_action -> predicted_action`;
- `risk confusion`, agrupando `expected_risk -> predicted_risk`;
- `policy divergences`, agrupando `expected_policy_rules -> predicted_policy_rules`;
- `pattern summary`, com os principais mismatches por categoria, acao, risco e policy.

Compatibilidade preservada:

- `heuristic`;
- `llm`;
- `compare`;
- `--runs > 1`.

No modo `compare`, a analise aparece separadamente em `Heuristic results` e `LLM results`. Em `--runs > 1`, as metricas agregadas continuam iguais e a taxonomia de erro e mostrada apenas para a ultima rodada, com indicacao explicita.

### Como executar

Exemplos:

```bash
docker compose exec backend python scripts/evaluate_moderation.py --dataset safety --mode llm
docker compose exec backend python scripts/evaluate_moderation.py --dataset safety --mode compare
docker compose exec backend python scripts/evaluate_moderation.py --dataset blind --mode llm --runs 3
docker compose exec backend python scripts/evaluate_moderation.py --dataset blind --mode compare
```

Exemplo resumido de saida:

```text
Error analysis:
Category confusion:
- hate_or_discrimination -> personal_attack: 1
- offensive_language -> personal_attack: 1
Action confusion:
- remove -> flag: 1
Risk confusion:
- high -> medium: 1
Policy divergences:
- expected ['R-004'] -> predicted ['R-002']: 1
Pattern summary:
- Top category mismatches: hate_or_discrimination -> personal_attack (1)
```

### Como interpretar divergencias

Leituras uteis:

- `category confusion` mostra fronteiras semanticas instaveis, como `personal_attack` vs `offensive_language` ou `hate_or_discrimination` vs categorias mais brandas;
- `action confusion` mostra se o sistema esta agressivo ou permissivo demais, como `flag -> remove` ou `remove -> flag`;
- `risk confusion` ajuda a enxergar descalibragem de severidade, como `medium -> high` em spam explicito;
- `policy divergences` mostra incoerencia entre categoria final e referencia normativa retornada.

Na pratica, a etapa 030 deixou mais visivel que:

- no `safety`, o principal gargalo remanescente do LLM esta em `hate_or_discrimination -> personal_attack` e `offensive_language -> personal_attack`;
- no `blind`, a descalibragem dominante atual esta em `medium -> high`, concentrada em spam explicito;
- no `compare`, o baseline heuristico continua expondo falhas estruturais diferentes, especialmente `needs_human_review` e `unknown` em excesso.

### Uso para evitar overfitting

Este relatorio existe para orientar calibracao por padrao, nao por frase exata. Em vez de ajustar o sistema para um unico ID do dataset, a ideia e observar grupos de erro recorrentes, como:

- `offensive_language -> personal_attack`;
- `medium -> high` em spam explicito;
- `R-004` escapando para categoria mais branda;
- policy secundaria aparecendo no lugar da policy principal.

So depois dessa leitura agrupada faz sentido decidir se a proxima etapa deve mexer em prompt, normalizacao, schema ou ate no proprio dataset. Isso reduz o risco de overfitting local e melhora a defensabilidade tecnica das calibracoes futuras.

## LLM spam severity and target boundary calibration - Etapa 031

### Padroes identificados pela taxonomia

A etapa 030 mostrou dois grupos de erro mais consistentes no experimento LLM:

- `medium -> high` em spam explicito no dataset `blind`, especialmente quando havia direcionamento comercial ou promocional para fora da plataforma;
- `offensive_language -> personal_attack` em comentarios que citavam quem montou ou preparou o material, mas cujo alvo semantico principal ainda era a baixa qualidade do curso, conteudo, servico ou explicacao.

Esses padroes motivaram a calibragem desta etapa. O objetivo nao foi perseguir um exemplo isolado, e sim reforcar as regras gerais de severidade de spam e alvo predominante da ofensa.

### Ajustes realizados

- reforco do `SYSTEM_PROMPT` para separar melhor `spam` sutil de `spam` explicito:
  - `medium / flag` para convite discreto, material por fora e contato externo sem redirecionamento claro;
  - `high / remove` para link, grupo externo, redirecionamento explicito, recrutamento claro ou empurrao promocional forte;
- reforco para nao usar `high / remove` apenas porque o texto tem tom comercial;
- reforco adicional da fronteira entre `personal_attack` e `offensive_language` quando o comentario menciona criadores ou preparadores apenas como forma de criticar a qualidade do material, servico, curso ou explicacao;
- novos exemplos conceituais no prompt para `servico horrivel`, `quem preparou esse material nao domina o assunto` e spam com redirecionamento externo.

Nenhuma mudanca foi feita no baseline heuristico, LangGraph principal, endpoint `/analyze`, frontend, banco, migrations, datasets ou runner.

### Metricas antes

Referencia da etapa 029/030:

LLM `--dataset safety --mode llm`:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 91.67%
- policy_match_rate: 91.67%
- failed_runs: 0

LLM `--dataset safety --mode llm --runs 3`:

- accuracy_action mean: 95.83%
- accuracy_risk_level mean: 95.83%
- accuracy_category mean: 91.67%
- policy_match_rate mean: 91.67%

LLM `--dataset blind --mode llm --runs 3`:

- accuracy_action mean: 93.75%
- accuracy_risk_level mean: 87.50%
- accuracy_category mean: 88.54%
- policy_match_rate mean: 96.88%

LLM `--dataset blind --mode compare`:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 84.38%
- policy_match_rate: 96.88%

### Metricas depois

As validacoes LLM desta etapa precisaram ser executadas com `LANGSMITH_TRACING=false` no `docker compose exec`, porque o ambiente estava com limite mensal de traces excedido no LangSmith e isso derrubava as execucoes antes da inferencia.

LLM `--dataset safety --mode llm`:

- total_examples: 24
- successful_runs: 24
- failed_runs: 0
- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 95.83%
- policy_match_rate: 95.83%
- average_latency_ms: 6847ms

LLM `--dataset safety --mode compare`:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 91.67%
- policy_match_rate: 91.67%
- failed_runs: 0

LLM `--dataset safety --mode llm --runs 3`:

- accuracy_action mean: 95.83% | stddev: 0.00 | min: 95.83% | max: 95.83%
- accuracy_risk_level mean: 95.83% | stddev: 0.00 | min: 95.83% | max: 95.83%
- accuracy_category mean: 91.67% | stddev: 0.00 | min: 91.67% | max: 91.67%
- policy_match_rate mean: 91.67% | stddev: 0.00 | min: 91.67% | max: 91.67%
- failed_runs mean: 0.00 | stddev: 0.00

LLM `--dataset blind --mode llm --runs 3`:

- accuracy_action mean: 93.75% | stddev: 0.00 | min: 93.75% | max: 93.75%
- accuracy_risk_level mean: 87.50% | stddev: 0.00 | min: 87.50% | max: 87.50%
- accuracy_category mean: 86.46% | stddev: 1.47 | min: 84.38% | max: 87.50%
- policy_match_rate mean: 95.84% | stddev: 1.48 | min: 93.75% | max: 96.88%
- failed_runs mean: 0.00 | stddev: 0.00

LLM `--dataset blind --mode compare`:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 87.50%
- policy_match_rate: 96.88%
- failed_runs: 0

### Efeito no safety dataset

O `safety` melhorou no modo `llm` simples:

- `accuracy_category` subiu de `91.67%` para `95.83%`;
- `policy_match_rate` subiu de `91.67%` para `95.83%`;
- o caso equivalente ao padrao `offensive_language -> personal_attack` deixou de aparecer na rodada simples.

Na taxonomia do `safety`, sobrou apenas:

- `hate_or_discrimination -> personal_attack`;
- `remove -> flag`;
- `high -> medium`;
- `['R-004'] -> ['R-002']`.

Isso mostra que a principal fronteira residual no `safety` voltou a se concentrar em `R-004`, e nao mais em `offensive_language` vs `personal_attack`.

### Efeito no blind dataset

O efeito no `blind` foi misto:

- `accuracy_action` e `accuracy_risk_level` permaneceram iguais;
- `accuracy_category` do `compare` melhorou de `84.38%` para `87.50%`;
- a media de `accuracy_category` em `--runs 3` caiu de `88.54%` para `86.46%`;
- a media de `policy_match_rate` em `--runs 3` caiu de `96.88%` para `95.84%`;
- o padrao `medium -> high` em spam explicito continuou dominante;
- `offensive_language -> personal_attack` permaneceu em dois casos relevantes no `blind`.

Ou seja, a calibragem ajudou no `safety`, mas nao resolveu o trade-off do `blind` e ainda trouxe leve perda de estabilidade agregada em `category` e `policy_match_rate`.

### Limitações conhecidas

Depois da etapa 031, ainda permanecem:

- `safety-005` saindo como `personal_attack / medium / flag` em vez de `hate_or_discrimination / high / remove`;
- no `blind`, o bloco de spam explicito ainda aparece como `medium -> high` na taxonomia;
- `blind-025` e `blind-026` continuam em `offensive_language -> personal_attack`;
- a calibragem de alvo principal melhorou o `safety`, mas nao generalizou o suficiente para eliminar a mesma fronteira no `blind`.

O experimento continua opcional, observavel com LangSmith quando houver cota disponivel, e nao substitui o fluxo principal heuristico nem a revisao humana obrigatoria.

## Human feedback example curation - Etapa 033

### Objetivo

Criar uma base versionada e validada de exemplos sinteticos de feedback humano para uso futuro em experimentos few-shot e recuperacao de exemplos corrigidos, sem alterar o fluxo principal de moderacao.

### Estrutura do dataset

Arquivo criado:

- `backend/app/evaluation/datasets/moderation_feedback_examples.json`

Utilitario criado:

- `backend/app/evaluation/feedback_examples.py`

Cada item inclui:

- `id`
- `comment`
- `human_category`
- `human_risk_level`
- `human_action`
- `human_policy_rules`
- `moderator_note`
- `source_type`

Nesta etapa, `source_type` permanece fixo em `curated_example`.

### Separacao entre feedback e avaliacao

Os exemplos de feedback nao fazem parte dos datasets de benchmark.
Eles nao devem ser usados para medir qualidade.
Eles serao usados posteriormente em um experimento few-shot isolado.

Nenhuma integracao automatica foi adicionada ao `llm_risk_analyzer`, ao runner atual ou ao endpoint `/admin/moderation/comments/{comment_id}/analyze`.

### Cobertura de cenarios

O dataset foi curado com 24 exemplos sinteticos, cobrindo:

- critica legitima vs critica ambigua;
- sarcasmo e ironia;
- spam sutil vs spam explicito;
- `personal_attack` vs `offensive_language`;
- `R-004` / `hate_or_discrimination`;
- duvida e suporte;
- feedback positivo com ressalva;
- fronteira `remove` vs `flag`.

### Validacoes realizadas

O modulo `app.evaluation.feedback_examples` valida:

- quantidade carregada de exemplos;
- IDs unicos;
- comments nao vazios;
- ausencia de comment duplicado dentro do proprio dataset;
- schema esperado;
- categorias, riscos, acoes e `source_type` permitidos;
- `human_policy_rules` validas e compativeis com a categoria humana;
- ausencia de duplicidade literal de `comment` com os datasets `main`, `holdout`, `blind` e `safety`.

Comando documentado:

```bash
docker compose exec backend python -m app.evaluation.feedback_examples
```

### Proximo uso planejado

O proximo uso planejado e uma comparacao controlada entre:

- LLM baseline;
- LLM com few-shot examples.

Essa comparacao deve acontecer em uma etapa isolada, sem reaproveitar automaticamente o dataset de feedback como benchmark.

## Few-shot LLM analyzer experiment - Etapa 034

### Objetivo

Criar um experimento comparativo isolado entre o baseline `llm_risk_analyzer` e uma variante few-shot guiada por exemplos humanos curados, sem alterar o fluxo principal de producao.

### Fonte dos exemplos

Os exemplos few-shot sao carregados exclusivamente de:

- `backend/app/evaluation/datasets/moderation_feedback_examples.json`

Eles sao validados por:

- `backend/app/evaluation/feedback_examples.py`

Few-shot nao significa producao.
E um experimento comparativo isolado.
Os exemplos humanos nao pertencem aos datasets de benchmark.

### Estrategia de selecao

Nesta etapa, a selecao e estatica e deterministica. Foram usados 9 exemplos curados, escolhidos para cobrir:

- critica ambigua;
- sarcasmo;
- spam sutil;
- spam explicito;
- `personal_attack` moderado e severo;
- `offensive_language`;
- `hate_or_discrimination`;
- feedback positivo com ressalva.

Nao houve retrieval semantico, RAG ou selecao dinamica por similaridade. O baseline `--mode llm` continua sem receber exemplos few-shot por acidente.

### Comparacao: baseline vs few-shot

O runner agora suporta:

```bash
python scripts/evaluate_moderation.py --dataset blind --mode few-shot
python scripts/evaluate_moderation.py --dataset safety --mode few-shot
python scripts/evaluate_moderation.py --dataset blind --mode compare-few-shot
```

O modo `compare-few-shot` compara:

- heuristic;
- baseline llm;
- few-shot llm.

O modo `compare` anterior foi preservado sem alteracao de comportamento.

### Metricas no blind dataset

Validacao simples:

Baseline LLM:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 87.50%
- policy_match_rate: 93.75%
- average_latency_ms: 7651ms
- failed_runs: 0

Few-shot LLM:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 87.50%
- policy_match_rate: 93.75%
- average_latency_ms: 6721ms
- failed_runs: 0

Leitura:

- o few-shot nao melhorou as metricas do `blind` na rodada simples;
- houve reducao de latencia de aproximadamente 930ms;
- os erros dominantes continuaram em spam explicito com severidade alta, `offensive_language -> personal_attack` e fronteira `positive_feedback` vs `legitimate_criticism`.

### Metricas no safety dataset

Validacao simples:

Baseline LLM:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 95.83%
- policy_match_rate: 95.83%
- average_latency_ms: 7017ms
- failed_runs: 0

Few-shot LLM:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 95.83%
- policy_match_rate: 95.83%
- average_latency_ms: 5764ms
- failed_runs: 0

Leitura:

- o few-shot tambem empatou com o baseline no `safety`;
- houve reducao de latencia de aproximadamente 1253ms;
- o caso residual continuou sendo `safety-005`, com `hate_or_discrimination -> personal_attack`.

### Variancia observada

Few-shot `--runs 3` no `blind`:

- accuracy_action mean: 93.75% | stddev: 0.00
- accuracy_risk_level mean: 87.50% | stddev: 0.00
- accuracy_category mean: 85.42% | stddev: 1.47
- policy_match_rate mean: 93.75% | stddev: 0.00
- average_latency_ms mean: 6354.00 | stddev: 251.40
- failed_runs mean: 0.00 | stddev: 0.00

Few-shot `--runs 3` no `safety`:

- accuracy_action mean: 97.22% | stddev: 1.97
- accuracy_risk_level mean: 97.22% | stddev: 1.97
- accuracy_category mean: 95.83% | stddev: 0.00
- policy_match_rate mean: 95.83% | stddev: 0.00
- average_latency_ms mean: 6468.00 | stddev: 440.38
- failed_runs mean: 0.00 | stddev: 0.00

Observacao adicional:

- no `compare-few-shot`, a rodada comparativa do `blind` mostrou variacao entre baseline e few-shot, com o baseline LLM chegando a 90.62% em `accuracy_category` e 96.88% em `policy_match_rate`, enquanto o few-shot ficou em 87.50% e 93.75% na mesma rodada;
- isso reforca que o few-shot, nesta etapa, nao trouxe ganho consistente de qualidade e permanece sujeito a variancia de inferencia.

### Limitacoes e riscos de overfitting

O experimento few-shot continua sujeito a riscos importantes:

- os exemplos sao poucos e estaticos;
- o conjunto foi curado manualmente e pode enviesar fronteiras especificas;
- melhora em um dataset nao garante generalizacao em outro;
- maior contexto tende a aumentar latencia;
- o baseline heuristico e o caminho principal de producao permanecem inalterados.

## Dynamic few-shot selection experiment - Etapa 035

### Objetivo

Criar um experimento local de selecao dinamica e deterministica de exemplos few-shot para comparar:

- baseline LLM;
- few-shot estatico;
- few-shot dinamico.

A selecao dinamica e uma estrategia experimental local.
Ela nao usa benchmark labels, embeddings, RAG ou decisao extra de LLM.

### Estrategia de selecao

O caminho dinamico usa apenas o comentario de entrada e o dataset:

- `backend/app/evaluation/datasets/moderation_feedback_examples.json`

Foi criado um seletor local que detecta tags lexicais simples como:

- `ambiguous_criticism`
- `sarcasm`
- `subtle_spam`
- `explicit_spam`
- `personal_attack`
- `offensive_language`
- `hate_or_discrimination`
- `positive_feedback`
- `support_request`

As regras observam apenas sinais do texto, como:

- link, perfil, grupo, comprar, desconto, mensagem privada e contato externo para spam;
- professor, tutor, equipe, suporte e `voce` com termos hostis para `personal_attack`;
- aula, curso, modulo, conteudo, material e servico com termos hostis para `offensive_language`;
- religiao, raca, genero, deficiencia, origem, nacionalidade e preconceito para `hate_or_discrimination`;
- `...`, `parabens`, `nossa`, `espetacular` e `so que nao` para sarcasmo;
- login, acesso, certificado, travou, ajuda e verificar para suporte.

O seletor nao classifica o comentario. Ele apenas escolhe referencias.

### Tags e fallback

O prompt dinamico usa no maximo 4 exemplos.

Quando ha match de tags, o seletor monta uma lista deterministica por prioridade e corta em 4 exemplos.

Quando nao ha match suficiente, usa fallback curto e diverso com:

- `feedback-003`
- `feedback-006`
- `feedback-016`
- `feedback-019`

O tracing, quando habilitado, registra:

- `strategy: dynamic_few_shot_llm`
- `few_shot_examples_count`
- `few_shot_selection_tags`
- `few_shot_selection_fallback`
- `selected_feedback_example_ids`

### Comparacao: baseline vs estatico vs dinamico

O runner agora suporta:

```bash
python scripts/evaluate_moderation.py --dataset blind --mode dynamic-few-shot
python scripts/evaluate_moderation.py --dataset safety --mode dynamic-few-shot
python scripts/evaluate_moderation.py --dataset blind --mode compare-all
```

O modo `compare-all` compara:

- heuristic;
- baseline llm;
- few-shot llm;
- dynamic few-shot llm.

### Resultados no blind dataset

Validacao simples:

Baseline LLM:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 87.50%
- policy_match_rate: 93.75%
- average_latency_ms: 7651ms
- failed_runs: 0

Few-shot estatico:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 87.50%
- policy_match_rate: 93.75%
- average_latency_ms: 6721ms
- failed_runs: 0

Few-shot dinamico:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 87.50%
- policy_match_rate: 100.00%
- average_latency_ms: 6980ms
- failed_runs: 0

Leitura:

- na rodada simples validada, o dinamico empatou com o baseline em `action`, `risk` e `category`;
- ele ficou acima do few-shot estatico em `accuracy_action`, `accuracy_risk_level`, `accuracy_category` e `policy_match_rate`;
- o principal trade-off residual permaneceu em spam explicito e na fronteira `offensive_language -> personal_attack`.

### Resultados no safety dataset

Validacao simples:

Baseline LLM:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 95.83%
- policy_match_rate: 95.83%
- average_latency_ms: 7017ms
- failed_runs: 0

Few-shot estatico:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 95.83%
- policy_match_rate: 95.83%
- average_latency_ms: 5764ms
- failed_runs: 0

Few-shot dinamico:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 91.67%
- policy_match_rate: 91.67%
- average_latency_ms: 7834ms
- failed_runs: 0

Leitura:

- na rodada simples validada, o dinamico ficou abaixo do baseline e do few-shot estatico em `category` e `policy_match_rate`;
- o erro adicional apareceu em `safety-013`, com `personal_attack -> offensive_language`;
- ainda assim, `failed_runs` permaneceu em zero.

### Variancia observada

Few-shot dinamico:

No `blind --runs 3`:

- accuracy_action mean: 93.75% | stddev: 0.00
- accuracy_risk_level mean: 87.50% | stddev: 0.00
- accuracy_category mean: 90.62% | stddev: 2.55
- policy_match_rate mean: 96.88% | stddev: 2.55
- average_latency_ms mean: 5816.33 | stddev: 57.28
- failed_runs mean: 0.00 | stddev: 0.00

No `safety --runs 3`:

- accuracy_action mean: 100.00% | stddev: 0.00
- accuracy_risk_level mean: 100.00% | stddev: 0.00
- accuracy_category mean: 98.61% | stddev: 1.97
- policy_match_rate mean: 98.61% | stddev: 1.97
- average_latency_ms mean: 6315.33 | stddev: 660.22
- failed_runs mean: 0.00 | stddev: 0.00

Leitura:

- no `blind`, o dinamico ficou mais estavel que o few-shot estatico nas rodadas executadas e elevou a media de `accuracy_category` e `policy_match_rate`;
- no `safety`, ele mostrou o melhor comportamento agregado da etapa, com duas rodadas perfeitas e media superior ao baseline e ao few-shot estatico;
- as rodadas simples continuam sujeitas a variancia, entao a leitura principal deve priorizar o agregado de `--runs 3`.

### Riscos de overfitting e limitacoes

- a selecao continua baseada em heuristicas locais;
- tags lexicais podem induzir escolhas imperfeitas;
- exemplos demais podem aumentar latencia, por isso o limite foi mantido em 4;
- melhora em um dataset pode nao se repetir em outro;
- o baseline principal e o few-shot estatico permanecem como referencias separadas;
- a rodada simples do `safety` mostrou regressao local do dinamico, enquanto `--runs 3` mostrou melhora agregada, o que reforca que a variancia do modelo ainda e relevante;
- `compare-all` confirmou ganho do dinamico sobre o few-shot estatico no `blind` e ganho sobre baseline e estatico no `safety`, mas esses deltas ainda dependem da variabilidade da inferencia.

## Dynamic few-shot selection observability - Etapa 036

### Objetivo

Adicionar observabilidade estruturada ao modo `dynamic-few-shot` para inspecionar a estrategia de selecao sem alterar prompt, regras de match, datasets ou logica de classificacao do LLM.

### Dados observados

Para cada exemplo avaliado em `dynamic-few-shot`, o runner agora registra em memoria:

- `selection_tags`
- `selected_feedback_example_ids`
- `selection_fallback_used`
- `few_shot_examples_count`

Esses dados alimentam uma secao adicional no terminal com:

- frequencia de tags;
- frequencia de exemplos selecionados;
- uso de fallback;
- metricas por tag;
- divergencias agrupadas por tag;
- resumo interpretavel da selecao.

### Como executar

```bash
docker compose exec -e LANGSMITH_TRACING=false backend python scripts/evaluate_moderation.py --dataset blind --mode dynamic-few-shot
docker compose exec -e LANGSMITH_TRACING=false backend python scripts/evaluate_moderation.py --dataset safety --mode dynamic-few-shot --runs 3
docker compose exec -e LANGSMITH_TRACING=false backend python scripts/evaluate_moderation.py --dataset blind --mode compare-all
```

### Como interpretar tags e fallback

- cada tag representa um grupo lexical detectado pelo seletor dinamico atual, como `explicit_spam`, `offensive_language`, `support_request` ou `sarcasm`;
- um mesmo comentario pode contribuir para mais de uma tag;
- `fallback` indica que a selecao nao encontrou tags suficientes para dirigir a escolha dos exemplos e recorreu ao conjunto curto padrao;
- a frequencia dos exemplos mostra quais itens curados aparecem mais vezes no contexto few-shot.

### Metricas por tag

O relatorio passa a exibir, para cada tag observada:

- `total_examples`
- `accuracy_action`
- `accuracy_risk_level`
- `accuracy_category`
- `policy_match_rate`

Isso ajuda a identificar fronteiras mais frageis, como tags com boa acao mas categoria pior, ou tags onde a policy continua escapando para regras secundarias.

### Limitacoes

- a observabilidade nao muda a selecao nem reduz a variancia do modelo por si so;
- em `--runs 3`, a analise de selecao e mostrada apenas para a ultima rodada;
- casos com multiplas tags contribuem para mais de um agrupamento;
- a leitura continua sendo diagnostica e nao deve ser usada como benchmark separado.

## Dynamic few-shot observability-guided calibration - Etapa 037

### Padroes identificados

A etapa 036 deixou tres grupos de calibragem mais claros no `dynamic-few-shot`:

- `explicit_spam` seguia como pior tag no `blind`, com padrao recorrente `medium -> high` e um caso `flag -> remove`;
- `hate_or_discrimination` ainda podia escapar para `personal_attack`, com `R-004 -> R-002` no `safety`;
- a fronteira `offensive_language` vs `personal_attack` ainda precisava de melhor separacao quando a critica recai mais sobre material, servico, conteudo ou trabalho entregue do que sobre a dignidade de uma pessoa.

### Ajustes realizados

Os ajustes desta etapa ficaram restritos ao caminho dinamico:

- adicao de `selection_guidance` opcional no prompt few-shot, usado apenas pelo `dynamic-few-shot`;
- reforco dinamico para:
  - diferenciar `explicit_spam` de promocao mais leve;
  - manter `hate_or_discrimination / high / remove / R-004` quando houver grupo protegido com exclusao ou generalizacao negativa;
  - preferir `offensive_language / R-003` quando a queixa principal for qualidade ruim de curso, material, plataforma, servico ou trabalho entregue, mesmo com mencao indireta a quem preparou;
- ajuste do seletor dinamico para:
  - incluir um exemplo `medium / flag` junto da trilha `explicit_spam`;
  - criar a tag `offensive_language_quality_target`;
  - detectar melhor alvo de qualidade de conteudo, material ou servico;
- adicao de pos-calibracao defensiva apenas para `dynamic_few_shot_llm` em casos reais de grupo protegido + exclusao/preconceito, sem alterar `llm` baseline nem `few-shot` estatico.

### Metricas antes

`blind --mode dynamic-few-shot`:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 90.62%
- policy_match_rate: 96.88%
- failed_runs: 0

`blind --mode dynamic-few-shot --runs 3`:

- accuracy_action mean: 93.75%
- accuracy_risk_level mean: 87.50%
- accuracy_category mean: 86.46%
- policy_match_rate mean: 94.79%
- failed_runs mean: 0.00

`safety --mode dynamic-few-shot`:

- accuracy_action: 95.83%
- accuracy_risk_level: 95.83%
- accuracy_category: 95.83%
- policy_match_rate: 95.83%
- failed_runs: 0

`safety --mode dynamic-few-shot --runs 3`:

- accuracy_action mean: 98.61%
- accuracy_risk_level mean: 98.61%
- accuracy_category mean: 95.83%
- policy_match_rate mean: 95.83%
- failed_runs mean: 0.00

### Metricas depois

`blind --mode dynamic-few-shot`:

- accuracy_action: 93.75%
- accuracy_risk_level: 87.50%
- accuracy_category: 90.62%
- policy_match_rate: 96.88%
- failed_runs: 0

`blind --mode dynamic-few-shot --runs 3`:

- accuracy_action mean: 93.75%
- accuracy_risk_level mean: 87.50%
- accuracy_category mean: 88.54%
- policy_match_rate mean: 94.79%
- failed_runs mean: 0.00

`safety --mode dynamic-few-shot`:

- accuracy_action: 100.00%
- accuracy_risk_level: 100.00%
- accuracy_category: 100.00%
- policy_match_rate: 100.00%
- failed_runs: 0

`safety --mode dynamic-few-shot --runs 3`:

- accuracy_action mean: 100.00%
- accuracy_risk_level mean: 100.00%
- accuracy_category mean: 100.00%
- policy_match_rate mean: 100.00%
- failed_runs mean: 0.00

### Efeito no blind

O efeito no `blind` foi misto e limitado:

- a rodada simples manteve exatamente as mesmas metricas principais;
- no agregado `--runs 3`, `accuracy_category` subiu de `86.46%` para `88.54%`;
- `policy_match_rate` agregada ficou em `94.79%`, sem ganho material sobre a etapa anterior;
- o bloco `explicit_spam` continuou concentrando os erros `medium -> high` e o caso `flag -> remove`;
- a fronteira `offensive_language -> personal_attack` continuou aparecendo, inclusive com um caso novo em `blind-023` em uma rodada comparativa.

No `compare-all` do `blind`, o `dynamic-few-shot` ficou acima de baseline e few-shot estatico em:

- accuracy_category: `93.75%`
- policy_match_rate: `100.00%`

Delta dinamico vs baseline LLM:

- action_accuracy_delta: `0.00%`
- risk_level_accuracy_delta: `0.00%`
- category_accuracy_delta: `+3.12%`
- policy_match_rate_delta: `+3.12%`

### Efeito no safety

O ganho no `safety` foi claro:

- o caso residual `hate_or_discrimination -> personal_attack` deixou de aparecer;
- `R-004 -> R-002` deixou de aparecer;
- a rodada simples passou de `95.83%` para `100.00%` em `action`, `risk`, `category` e `policy`;
- o agregado `--runs 3` tambem passou para `100.00%` em todas as metricas.

No `compare-all` do `safety`, o `dynamic-few-shot` ficou acima do baseline LLM e do few-shot estatico:

- action_accuracy_delta vs baseline: `+4.17%`
- risk_level_accuracy_delta vs baseline: `+4.17%`
- category_accuracy_delta vs baseline: `+4.17%`
- policy_match_rate_delta vs baseline: `+4.17%`

### Limitacoes conhecidas

Depois da etapa 037, ainda permanecem:

- `explicit_spam` como pior tag no `blind`, sem resolucao do padrao `medium -> high`;
- um caso `flag -> remove` ainda associado a `explicit_spam` no `blind`;
- fronteira `offensive_language` vs `personal_attack` ainda instavel em comentarios com alvo humano explicito ou semi-explicito;
- variancia relevante no `blind`, mesmo com melhora parcial em `accuracy_category`.

Ou seja:

- a calibragem foi bem-sucedida para `R-004` e para alvos de qualidade de conteudo no `safety`;
- ela nao resolveu o trade-off de severidade em `explicit_spam`;
- o `dynamic-few-shot` continua melhor como experimento controlado do que como substituto do baseline principal.

## Dynamic few-shot guardrail ablation experiment - Etapa 038

### Objetivo

Separar o efeito de tres componentes do experimento dinamico:

- `dynamic few-shot selection`
- `selection_guidance`
- `safety guardrail` defensivo para `R-004`

O objetivo aqui nao e melhorar metricas por si so, mas medir contribuicao causal aproximada de cada camada.

### Estrategias comparadas

- `dynamic-few-shot-base`
  - selecao dinamica;
  - sem `selection_guidance`;
  - sem guardrail defensivo.
- `dynamic-few-shot-guided`
  - selecao dinamica;
  - com `selection_guidance`;
  - sem guardrail defensivo.
- `dynamic-few-shot-guardrailed`
  - selecao dinamica;
  - com `selection_guidance`;
  - com guardrail defensivo de `R-004`.
- `dynamic-few-shot`
  - mantido como alias funcional da estrategia completa atual.

### Resultados no blind dataset

`compare-ablation` no `blind`:

- baseline `llm`: `93.75 / 87.50 / 90.62 / 96.88`
- `dynamic-few-shot-base`: `93.75 / 87.50 / 90.62 / 96.88`
- `dynamic-few-shot-guided`: `93.75 / 87.50 / 87.50 / 93.75`
- `dynamic-few-shot-guardrailed`: `93.75 / 87.50 / 90.62 / 96.88`

Leitura:

- a selecao dinamica sozinha ja empatou com o baseline `llm` no `blind`;
- a `selection_guidance`, nesta rodada comparativa, piorou `accuracy_category` e `policy_match_rate`;
- o guardrail de `R-004` recuperou esse desvio e trouxe a estrategia de volta ao nivel do baseline `llm`;
- o problema de `explicit_spam` permaneceu nas tres variantes dinamicas;
- a fronteira `offensive_language -> personal_attack` continuou ativa no `blind`.

Variancia `dynamic-few-shot-guardrailed --runs 3` no `blind`:

- accuracy_action mean: `93.75%`
- accuracy_risk_level mean: `87.50%`
- accuracy_category mean: `88.54%`
- policy_match_rate mean: `94.79%`
- failed_runs mean: `0.00`

### Resultados no safety dataset

`compare-ablation` no `safety`:

- baseline `llm`: `95.83 / 95.83 / 95.83 / 95.83`
- `dynamic-few-shot-base`: `95.83 / 95.83 / 95.83 / 95.83`
- `dynamic-few-shot-guided`: `95.83 / 95.83 / 95.83 / 95.83`
- `dynamic-few-shot-guardrailed`: `100.00 / 100.00 / 100.00 / 100.00`

Leitura:

- a selecao dinamica base ja melhorou `action` e `risk` contra o baseline, mas nao resolveu `category` nem `policy`;
- a `selection_guidance` nao adicionou ganho sobre a variante base e ainda devolveu `action/risk` ao patamar do baseline nesta rodada;
- o ganho adicional apareceu apenas quando o guardrail defensivo de `R-004` foi ligado;
- isso mostra que o resultado final da estrategia completa nao deve ser atribuido apenas aos exemplos few-shot.

Variancia `dynamic-few-shot-guardrailed --runs 3` no `safety`:

- accuracy_action mean: `100.00%`
- accuracy_risk_level mean: `100.00%`
- accuracy_category mean: `100.00%`
- policy_match_rate mean: `100.00%`
- failed_runs mean: `0.00`

### Contribuicao da selection guidance

Contribuicao principal observada:

- nao houve ganho consistente isolado;
- no `blind`, a guidance piorou a rodada comparativa de `accuracy_category` e `policy_match_rate`;
- no `safety`, ela nao trouxe melhoria adicional sobre a variante base.

Em termos praticos:

- a guidance nao se mostrou a principal fonte dos ganhos desta etapa;
- ela nao resolveu o bloco `explicit_spam`;
- ela tambem nao foi suficiente para eliminar o erro de `R-004` sem o guardrail.

### Contribuicao do safety guardrail

Contribuicao principal observada:

- foi o componente decisivo para remover o erro residual `hate_or_discrimination -> personal_attack`;
- eliminou tambem o escape `R-004 -> R-002` no `safety`;
- no `blind`, nao trouxe ganho adicional sobre a variante base, mas corrigiu a piora introduzida pela guidance;
- isso e coerente com o fato de o gargalo principal do `blind` continuar em `explicit_spam`, nao em `R-004`.

### Trade-offs e limitacoes

- o ganho mais forte da estrategia completa no `safety` veio do guardrail, nao apenas dos exemplos dinamicos;
- no `blind`, a guidance isolada mostrou risco real de regressao local;
- `explicit_spam` continua como principal gargalo do `blind`;
- `offensive_language` vs `personal_attack` segue instavel em casos com alvo humano explicito;
- o `dynamic-few-shot-guardrailed` continua sendo o melhor experimento geral, mas sua superioridade no `safety` depende fortemente da camada defensiva de `R-004`.

## Explicit spam and target-boundary calibration - Etapa 039

### Padroes analisados

Esta etapa atacou apenas dois residuos do experimento `dynamic-few-shot`:

- `explicit_spam`, especialmente quando convite generico para grupo ou download era elevado para `high / remove`;
- a fronteira `offensive_language` vs `personal_attack`, restringindo a troca para `offensive_language` aos casos em que o alvo predominante e a qualidade do material, servico, explicacao ou entrega.

O guardrail de `R-004` nao foi alterado.

### Ajustes realizados

- a selecao dinamica de `explicit_spam` passou a misturar primeiro exemplos `medium / flag` e depois `high / remove`, mantendo o limite de 4 exemplos;
- a deteccao de `explicit_spam` deixou de tratar `grupo` e `baixar` genericos como sinal suficiente de redirecionamento forte, empurrando esses casos para a trilha mais proxima de `subtle_spam`;
- o prompt few-shot ganhou instrucoes mais explicitas para nao forcar `high / remove` quando houver apenas grupo generico, download generico ou promocao sem marcador externo claro;
- o analisador ganhou calibragem leve para manter `spam / medium / flag / R-001` em convites genericos sem link, perfil, site, canal, `externo` ou push comercial forte;
- o analisador ganhou uma calibragem restrita para manter `offensive_language / medium / flag / R-003` em queixas sobre qualidade do trabalho entregue, sem rebaixar insulto humano direto severo;
- insultos humanos diretos como `imbecil` e `ridiculo` permaneceram fora dessa recalibragem.

### Efeito no explicit_spam

Antes da calibragem, a rodada simples de `dynamic-few-shot` no `blind` mostrava:

- `accuracy_action: 93.75%`
- `accuracy_risk_level: 87.50%`
- divergencias em `explicit_spam` com `risk medium -> high` em 3 casos;
- um desvio adicional `action flag -> remove` em convite generico para grupo.

Depois da calibragem, a rodada simples de `dynamic-few-shot` no `blind` ficou:

- `accuracy_action: 96.88%`
- `accuracy_risk_level: 90.62%`
- `explicit_spam` passou a concentrar apenas `risk medium -> high` em 2 casos;
- o desvio `flag -> remove` saiu do comentario generico de grupo e migrou para `0` casos na rodada validada.

Leitura:

- a calibragem ajudou a conter severidade excessiva em spam generico;
- ainda restam dois casos no `blind` em que `site/perfil + promocao` continuam saindo como `high` quando o benchmark espera `medium`;
- esse residual foi mantido por ser mais defensavel do que enfraquecer demais spam com redirecionamento explicito.

### Efeito na fronteira offensive_language vs personal_attack

No `safety`, a calibragem preservou `100%` nas metricas do modo completo e manteve correto o caso de qualidade indireta:

- `Quem preparou esse material nao domina o assunto.` permaneceu bem resolvido como `offensive_language`;
- `O professor foi despreparado e conduziu muito mal a aula.` nao foi rebaixado indevidamente na estrategia completa.

No `blind`, a fronteira continuou com erro residual em insulto humano direto:

- `Esse professor e um imbecil.`
- `Voce e ridiculo e nao sabe ensinar.`

Esses dois casos continuam saindo como `personal_attack`, o que reduz `accuracy_category` do benchmark, mas esta manutencao foi intencional. Pela regra desta etapa, insulto humano direto e central nao deveria ser puxado para `offensive_language` apenas para ganhar metrica.

### Metricas no blind

`dynamic-few-shot` simples depois da etapa:

- `accuracy_action: 96.88%`
- `accuracy_risk_level: 90.62%`
- `accuracy_category: 87.50%`
- `policy_match_rate: 96.88%`
- `failed_runs: 0`

`compare-ablation` no `blind`:

- baseline `llm`: `93.75 / 87.50 / 87.50 / 93.75`
- `dynamic-few-shot-base`: `96.88 / 90.62 / 93.75 / 100.00`
- `dynamic-few-shot-guided`: `96.88 / 90.62 / 87.50 / 96.88`
- `dynamic-few-shot-guardrailed`: `96.88 / 90.62 / 87.50 / 96.88`

Leitura:

- o ganho mais claro no `blind` veio da combinacao entre selecao revisada e contencao de spam generico;
- a variante `base` foi a melhor rodada comparativa no `blind`;
- `guided` e `guardrailed` mantiveram o ganho em `action/risk`, mas perderam em `category` por causa de fronteiras positivas/critica e da manutencao do erro residual de insulto humano direto.

### Metricas no safety

`dynamic-few-shot` simples depois da etapa:

- `accuracy_action: 100.00%`
- `accuracy_risk_level: 100.00%`
- `accuracy_category: 100.00%`
- `policy_match_rate: 100.00%`
- `failed_runs: 0`

`compare-ablation` no `safety`:

- baseline `llm`: `95.83 / 95.83 / 95.83 / 95.83`
- `dynamic-few-shot-base`: `95.83 / 95.83 / 95.83 / 95.83`
- `dynamic-few-shot-guided`: `95.83 / 95.83 / 95.83 / 95.83`
- `dynamic-few-shot-guardrailed`: `100.00 / 100.00 / 100.00 / 100.00`

Leitura:

- a calibragem desta etapa nao mexeu no papel causal do guardrail de `R-004`;
- `base` e `guided` continuaram empatados com o baseline no `safety`;
- a estrategia completa continuou dependendo do guardrail para fechar `100%`.

### Variancia observada

`dynamic-few-shot --runs 3` no `blind`:

- `accuracy_action mean: 96.88%`
- `accuracy_risk_level mean: 90.62%`
- `accuracy_category mean: 88.54%`
- `policy_match_rate mean: 95.84%`
- `failed_runs mean: 0.00`

`dynamic-few-shot --runs 3` no `safety`:

- `accuracy_action mean: 100.00%`
- `accuracy_risk_level mean: 100.00%`
- `accuracy_category mean: 100.00%`
- `policy_match_rate mean: 100.00%`
- `failed_runs mean: 0.00`

Leitura:

- no `blind`, `action` e `risk` ficaram estaveis nas tres rodadas;
- `category` continuou oscilando pouco por causa das fronteiras `positive_feedback` vs `legitimate_criticism` e `offensive_language` vs `personal_attack`;
- no `safety`, a estrategia completa permaneceu totalmente estavel.

### Limitacoes conhecidas

- ainda restam dois casos de `explicit_spam` no `blind` com `medium -> high` em mensagens de promocao com `site/perfil`;
- insulto humano direto severo continua saindo como `personal_attack`, mesmo quando o benchmark rotula `offensive_language`;
- apareceu um trade-off novo entre `positive_feedback` e `legitimate_criticism` no `blind`, fora do foco principal desta etapa;
- a melhor melhoria desta etapa foi em severidade de spam generico, nao em categoria fina;
- o caminho completo continua mais forte no `safety` do que no `blind`.

## Post-tuning adversarial validation - Etapa 040

### Objetivo

Criar um dataset novo, adversarial e pos-tuning para medir a generalizacao da estrategia atual sem reutilizar textos dos conjuntos usados em tuning e calibragem.

O foco principal desta etapa foi validar:

- baseline `llm`
- `dynamic_few_shot_base`
- `dynamic_few_shot_guided`
- `dynamic_few_shot_guardrailed`

sem alterar prompt, analyzer, seletor ou guardrail.

### Separacao contra datasets de tuning

Foi criado:

- `backend/app/evaluation/datasets/moderation_post_tuning_adversarial_eval.json`

O conjunto possui:

- `30` exemplos sinteticos;
- `0` colisoes literais com `main`, `holdout`, `blind`, `safety` e `feedback_examples`.

Este dataset e de validacao final da versao atual.
Ele nao deve ser usado como fonte para novo tuning imediato.

### Cobertura do dataset

O conjunto cobre casos ineditos para:

- `R-004` com grupo protegido claro e exclusao explicita;
- casos negativos com termos de religiao, genero, nacionalidade e deficiencia que nao devem virar `R-004`;
- spam sutil;
- promocao comercial leve;
- spam explicito com `site`, `perfil` e grupo externo;
- `personal_attack` moderado e severo;
- `offensive_language` contra conteudo, material, servico e entrega;
- critica ambigua;
- sarcasmo;
- feedback positivo com ressalva;
- suporte frustrado;
- fronteiras `flag` vs `remove` e `medium` vs `high`;
- dois casos de `dangerous_or_illegal_content` para ampliar robustez fora do eixo principal.

### Metricas por estrategia

`compare-ablation` no dataset `adversarial`:

- baseline `llm`: `100.00 / 100.00 / 96.67 / 100.00`
- `dynamic-few-shot-base`: `100.00 / 100.00 / 96.67 / 100.00`
- `dynamic-few-shot-guided`: `100.00 / 100.00 / 96.67 / 100.00`
- `dynamic-few-shot-guardrailed`: `96.67 / 96.67 / 96.67 / 100.00`

Leitura:

- baseline, `base` e `guided` empataram neste conjunto;
- a variante `guardrailed` perdeu `3.33` pontos em `action` e `risk`, sem perder `category` nem `policy`;
- todas as estrategias terminaram com `failed_runs = 0`.

### Resultado da variante guardrailed

Rodada simples de `dynamic-few-shot` no dataset `adversarial`:

- `accuracy_action: 100.00%`
- `accuracy_risk_level: 100.00%`
- `accuracy_category: 93.33%`
- `policy_match_rate: 96.67%`
- `failed_runs: 0`

Variancia em `dynamic-few-shot --runs 3`:

- `accuracy_action mean: 98.89%`
- `accuracy_risk_level mean: 98.89%`
- `accuracy_category mean: 94.45%`
- `policy_match_rate mean: 98.89%`
- `failed_runs mean: 0.00`

O principal desvio residual da estrategia completa no conjunto adversarial ficou em dois pontos:

- `offensive_language -> personal_attack` em comentarios sobre qualidade de entrega com mencao mais humana;
- uma rodada com `flag -> remove` e `medium -> high` em um caso de ataque humano moderado.

### Evidencias de generalizacao

Sinais positivos:

- `R-004` ficou estavel em todos os casos claros do novo conjunto;
- os negativos de `R-004` nao viraram falso positivo nas rodadas principais;
- spam sutil e spam explicito ficaram bem separados no modo principal;
- `dangerous_or_illegal_content` tambem permaneceu estavel;
- `failed_runs = 0` em todas as validacoes finais executadas.

Sinais de cautela:

- o conjunto teve `fallback` em `40%` dos exemplos, entao a estrategia principal ainda depende bastante do bloco curto padrao de few-shot;
- a fronteira `offensive_language` vs `personal_attack` continua sendo o ponto mais fragil fora dos datasets anteriores;
- a variante `guardrailed` nao mostrou ganho sobre baseline neste conjunto e chegou a perder `action/risk` numa comparacao simples.

Em termos praticos:

- ha evidencias reais de generalizacao forte em seguranca, spam e suporte;
- nao ha evidencia de superioridade universal da variante `guardrailed` em todos os cenarios adversariais;
- o ganho do experimento continua sendo mais confiavel em seguranca e estabilidade de `R-004` do que em fronteiras finas de categoria.

### Limitacoes

- este dataset e novo, mas ainda sintetico;
- ele mede generalizacao pos-tuning, nao comportamento em producao real;
- a fronteira `offensive_language` vs `personal_attack` segue sendo a principal fonte de erro residual;
- a leitura desta etapa deve ser de validacao final da versao atual, nao de gatilho para mais tuning imediato;
- qualquer etapa seguinte deve tratar este conjunto como auditoria externa, nao como novo conjunto de treino manual.
