"use client";

import { type ReactNode } from "react";
import { Bot, FileClock, MessageSquare, UserCheck } from "lucide-react";

import { HumanReviewForm } from "@/components/moderation/human-review-form";
import { StatusBadge } from "@/components/moderation/status-badge";
import { ValueBadge } from "@/components/moderation/value-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDateTime, formatLabel, formatMetadata } from "@/lib/moderation";
import { getDecisionComparison, getReviewableRunId, type RecommendationComparison } from "@/lib/review-comparison";
import type { ReviewSnapshot } from "@/lib/review-data";
import type { ModerationComment, ModerationDecision, ModerationRun, ModerationStep } from "@/services/moderationApi";

const STEP_DESCRIPTIONS: Record<string, string> = {
  input_guard: "Valida se o comentário tem conteúdo mínimo e pode seguir para análise.",
  intent_router: "Define a rota inicial do grafo.",
  spam_fast_path: "Aplica caminho rapido para spam evidente.",
  toxic_fast_path: "Aplica caminho rapido para ofensa evidente.",
  low_risk_path: "Classifica comentários de baixo risco.",
  ambiguous_deep_review: "Mantém casos ambíguos em revisão conservadora.",
  fallback_human_review: "Encaminha para decisão humana quando não há rota segura.",
  guideline_retriever: "Relaciona o comentário com regras da comunidade.",
  risk_analyzer: "Consolida categoria, risco e ação recomendada.",
  confidence_gate: "Decide se o critic agent deve revisar a recomendação.",
  critic_agent: "Reavalia proporcionalidade e risco de falso positivo.",
  decision_builder: "Monta a recomendação final da análise.",
};

export function OriginalCommentCard({ comment }: { comment: ModerationComment }) {
  return (
    <Card className="border-[var(--border)] bg-[var(--surface)]">
      <CardHeader>
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <MessageSquare className="h-5 w-5 text-[var(--accent-secondary)]" />
              Comentário original
            </CardTitle>
            <CardDescription>
              {comment.course_name ?? "Curso não informado"} / {comment.lesson_name ?? "Aula não informada"}
            </CardDescription>
          </div>
          <StatusBadge status={comment.status} />
        </div>
      </CardHeader>
      <CardContent className="grid gap-5">
        <div className="grid gap-1">
          <p className="text-sm font-medium">{comment.author_name}</p>
          <p className="text-sm text-[var(--muted-foreground)]">
            Criado em {formatDateTime(comment.created_at)}
          </p>
        </div>

        <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-5">
          <p className="whitespace-pre-wrap text-sm leading-7">{comment.content}</p>
        </div>
      </CardContent>
    </Card>
  );
}

export function AiRecommendationCard({
  latestRun,
  isAnalyzing,
  analysisErrorMessage,
  analysisSuccessMessage,
  onAnalyze,
}: {
  latestRun: ModerationRun | null;
  isAnalyzing: boolean;
  analysisErrorMessage: string;
  analysisSuccessMessage: string;
  onAnalyze: () => void;
}) {
  const policyReferences = latestRun?.policy_references ?? [];

  return (
    <Card className="border-[var(--border)] bg-[var(--surface)]">
      <CardHeader>
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Bot className="h-5 w-5 text-[var(--accent-secondary)]" />
              Análise e recomendação da IA
            </CardTitle>
            <CardDescription>
              A recomendação ajuda a priorizar a revisão. Ela não decide pelo moderador.
            </CardDescription>
          </div>
          <Button type="button" onClick={onAnalyze} disabled={isAnalyzing}>
            {isAnalyzing ? "Executando análise..." : "Executar análise"}
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4 text-sm leading-7 text-[var(--muted-foreground)]">
          A IA recomenda. O moderador decide.
        </div>

        {analysisErrorMessage ? (
          <Alert role="alert" className="border-[var(--danger-border)] bg-[var(--danger-soft)] text-[var(--danger)]">
            {analysisErrorMessage}
          </Alert>
        ) : null}

        {analysisSuccessMessage ? (
          <Alert role="status" className="border-emerald-200 bg-emerald-50 text-emerald-800">
            {analysisSuccessMessage}
          </Alert>
        ) : null}

        {latestRun === null ? (
          <StatePanel
            title="Sem análise"
            description="Execute a análise para ver categoria sugerida, risco, ação recomendada e regras relacionadas."
          />
        ) : (
          <div className="grid gap-5">
            <div className="grid gap-3 md:grid-cols-3">
              <Fact label="Status" value={<StatusBadge status={latestRun.status} />} />
              <Fact label="Rota" value={latestRun.route ?? "-"} />
              <Fact
                label="Ação recomendada"
                value={
                  latestRun.recommended_action ? (
                    <ValueBadge
                      value={latestRun.recommended_action}
                      label={formatLabel(latestRun.recommended_action)}
                    />
                  ) : (
                    "-"
                  )
                }
              />
              <Fact
                label="Risco"
                value={
                  latestRun.risk_level ? (
                    <ValueBadge
                      value={latestRun.risk_level}
                      label={formatLabel(latestRun.risk_level)}
                    />
                  ) : (
                    "-"
                  )
                }
              />
              <Fact label="Categoria" value={latestRun.category ? formatLabel(latestRun.category) : "-"} />
              <Fact
                label="Confianca"
                value={latestRun.confidence === null ? "-" : latestRun.confidence.toFixed(2)}
              />
              <Fact label="Critic agent" value={latestRun.critic_applied ? "Aplicado" : "Não aplicado"} />
              <Fact
                label="Revisão humana"
                value={latestRun.requires_human_review ? "Obrigatória" : "Não sinalizada"}
              />
              <Fact label="Criado em" value={formatDateTime(latestRun.created_at)} />
            </div>

            <div>
              <p className="text-sm font-medium text-[var(--muted-foreground)]">Justificativa</p>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-7">
                {latestRun.ai_justification ?? "Sem justificativa registrada."}
              </p>
            </div>

            <div>
              <p className="text-sm font-medium text-[var(--muted-foreground)]">Regras relacionadas</p>
              {policyReferences.length === 0 ? (
                <p className="mt-2 text-sm text-[var(--muted-foreground)]">
                  Nenhuma regra relacionada encontrada.
                </p>
              ) : (
                <div className="mt-3 grid gap-2">
                  {policyReferences.map((reference) => (
                    <div
                      key={`${latestRun.id}-${reference.code}`}
                      className="rounded-md border border-[var(--border)] bg-[var(--surface-soft)] px-3 py-2 text-sm"
                    >
                      <span className="font-medium">{reference.code}</span> / {reference.title} /{" "}
                      {formatLabel(reference.severity)}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function HumanDecisionCard({
  commentId,
  latestRun,
  latestDecision,
  comparison,
  onSaved,
  reviewUnavailable,
}: {
  commentId: string;
  latestRun: ModerationRun | null;
  latestDecision: ModerationDecision | null;
  comparison: RecommendationComparison;
  onSaved: (snapshot: ReviewSnapshot) => void;
  reviewUnavailable: boolean;
}) {
  const policyReferences = latestRun?.policy_references ?? [];
  const recommendationSummary = getOperationalRecommendationSummary(latestRun);

  return (
    <Card className="border-[var(--accent-border)] bg-[var(--surface)]">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <UserCheck className="h-5 w-5 text-[var(--accent-secondary)]" />
          Decisão humana
        </CardTitle>
        <CardDescription>
          A decisão final pertence ao moderador e fica registrada para auditoria.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-6">
        <div className="rounded-lg border border-[var(--accent-border)] bg-[var(--accent-soft)] p-4">
          <p className="text-sm font-semibold">Decisão recomendada</p>
          <p className="mt-2 text-sm leading-7">{recommendationSummary}</p>

          <dl className="mt-4 grid gap-3 md:grid-cols-3">
            <Fact
              label="Ação recomendada"
              value={
                latestRun?.recommended_action ? (
                  <ValueBadge
                    value={latestRun.recommended_action}
                    label={formatLabel(latestRun.recommended_action)}
                  />
                ) : (
                  "Sem análise"
                )
              }
            />
            <Fact
              label="Categoria sugerida"
              value={latestRun?.category ? formatLabel(latestRun.category) : "Sem análise"}
            />
            <Fact
              label="Nível de risco"
              value={
                latestRun?.risk_level ? (
                  <ValueBadge
                    value={latestRun.risk_level}
                    label={formatLabel(latestRun.risk_level)}
                  />
                ) : (
                  "Sem análise"
                )
              }
            />
          </dl>

          <div className="mt-4">
            <p className="text-sm font-medium text-[var(--muted-foreground)]">Regras relacionadas</p>
            {policyReferences.length === 0 ? (
              <p className="mt-2 text-sm text-[var(--muted-foreground)]">
                Nenhuma regra relacionada disponível para esta recomendação.
              </p>
            ) : (
              <div className="mt-2 flex flex-wrap gap-2">
                {policyReferences.map((reference) => (
                  <ValueBadge
                    key={`${latestRun?.id}-${reference.code}`}
                    value={reference.severity}
                    label={`${reference.code} / ${reference.title}`}
                  />
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4">
            <p className="text-sm font-medium text-[var(--muted-foreground)]">Recomendação na última decisão</p>
            <p className="mt-2 text-sm">
              {comparison.recommendedAction ? formatLabel(comparison.recommendedAction) : comparison.label}
            </p>
          </div>
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4">
            <p className="text-sm font-medium text-[var(--muted-foreground)]">Decisão humana final</p>
            <p className="mt-2 text-sm">
              {latestDecision?.human_decision ? formatLabel(latestDecision.human_decision) : "Pendente"}
            </p>
          </div>
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4">
            <p className="text-sm font-medium text-[var(--muted-foreground)]">Comparação</p>
            <div className="mt-2">
              <ValueBadge value={comparison.key} label={comparison.label} />
            </div>
            <p className="mt-2 text-xs leading-5 text-[var(--muted-foreground)]">
              {comparison.description}
            </p>
          </div>
        </div>

        {comparison.key === "divergence" ? (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm leading-7 text-amber-900">
            <p className="font-medium">Divergência registrada como evidência de revisão humana.</p>
            <p className="mt-1">
              IA recomendou:{" "}
              <span className="font-semibold">
                {comparison.recommendedAction ? formatLabel(comparison.recommendedAction) : "-"}
              </span>
              . Moderador decidiu:{" "}
              <span className="font-semibold">
                {latestDecision?.human_decision ? formatLabel(latestDecision.human_decision) : "-"}
              </span>
              .
            </p>
          </div>
        ) : null}

        {latestDecision ? (
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4">
            <p className="text-sm font-medium text-[var(--muted-foreground)]">Última decisão registrada</p>
            <dl className="mt-3 grid gap-3 md:grid-cols-2">
              <Fact label="Decisão" value={formatLabel(latestDecision.human_decision)} />
              <Fact label="Run revisado" value={comparison.reviewedRun?.id ?? "Sem análise vinculada"} />
              <Fact
                label="Categoria final"
                value={latestDecision.human_category ? formatLabel(latestDecision.human_category) : "-"}
              />
              <Fact
                label="Risco final"
                value={latestDecision.human_risk_level ? formatLabel(latestDecision.human_risk_level) : "-"}
              />
              <Fact label="Decidido em" value={formatDateTime(latestDecision.decided_at)} />
            </dl>

            {latestDecision.moderator_note ? (
              <TextBlock label="Nota do moderador" value={latestDecision.moderator_note} />
            ) : null}

            {latestDecision.final_content ? (
              <TextBlock label="Conteúdo final editado" value={latestDecision.final_content} />
            ) : null}
          </div>
        ) : (
          <StatePanel
            title="Sem decisão humana"
            description="Registre a decisão final depois de revisar o comentário e a recomendação."
          />
        )}

        {reviewUnavailable ? (
          <StatePanel
            title="Recarregue antes de decidir"
            description="Uma nova análise foi salva, mas a lista de runs não pôde ser atualizada. Recarregue a página para escolher o run correto."
            tone="danger"
          />
        ) : (
          <HumanReviewForm
            commentId={commentId}
            reviewedRunId={getReviewableRunId(latestRun)}
            onSaved={onSaved}
          />
        )}
      </CardContent>
    </Card>
  );
}

export function AuditCard({
  comment,
  latestRun,
  previousRuns,
  latestRunSteps,
  decisions,
  runs,
}: {
  comment: ModerationComment;
  latestRun: ModerationRun | null;
  previousRuns: ModerationRun[];
  latestRunSteps: ModerationStep[];
  decisions: ModerationDecision[];
  runs: ModerationRun[];
}) {
  return (
    <Card id="audit" className="border-[var(--border)] bg-[var(--surface)]">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FileClock className="h-5 w-5 text-[var(--accent-secondary)]" />
          Auditoria e histórico
        </CardTitle>
        <CardDescription>
          Dados técnicos ficam acessíveis sem competir com a decisão operacional.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <AuditSection title="Ultimo run e metadata" defaultOpen={false}>
          {latestRun ? (
            <div className="grid gap-4">
              <dl className="grid gap-3 md:grid-cols-3">
                <Fact label="Run" value={latestRun.id} />
                <Fact label="Status" value={latestRun.status} />
                <Fact label="Rota" value={latestRun.route ?? "-"} />
                <Fact label="Atualizado em" value={formatDateTime(latestRun.updated_at)} />
                <Fact label="Início" value={latestRun.started_at ? formatDateTime(latestRun.started_at) : "-"} />
                <Fact label="Fim" value={latestRun.finished_at ? formatDateTime(latestRun.finished_at) : "-"} />
              </dl>
              <CodeBlock value={formatMetadata(latestRun.metadata ?? {})} />
            </div>
          ) : (
            <StatePanel title="Sem run" description="Nenhuma análise foi registrada para este comentário." />
          )}
        </AuditSection>

        <AuditSection title="Steps do grafo" defaultOpen={false}>
          {latestRun === null ? (
            <StatePanel title="Sem steps" description="Execute uma análise para visualizar os steps do grafo." />
          ) : latestRunSteps.length === 0 ? (
            <StatePanel title="Sem steps" description="Nenhum step registrado para esta análise." />
          ) : (
            <div className="grid gap-3">
              {latestRunSteps.map((step) => (
                <details
                  key={step.id}
                  className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)]"
                >
                  <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-3 px-4 py-3">
                    <div>
                      <p className="text-sm font-medium">{step.node_name}</p>
                      <p className="text-xs leading-5 text-[var(--muted-foreground)]">
                        {STEP_DESCRIPTIONS[step.node_name] ?? "Etapa interna registrada para auditoria."}
                      </p>
                    </div>
                    <span className="text-sm text-[var(--muted-foreground)]">
                      {step.duration_ms === null ? "-" : `${step.duration_ms} ms`}
                    </span>
                  </summary>
                  <div className="border-t border-[var(--border)] p-4">
                    <dl className="grid gap-3 md:grid-cols-3">
                      <Fact label="Status" value={step.status} />
                      <Fact label="Criado em" value={formatDateTime(step.created_at)} />
                      <Fact label="Modelo" value={step.model ?? "-"} />
                      <Fact label="Input tokens" value={step.input_tokens === null ? "-" : String(step.input_tokens)} />
                      <Fact label="Output tokens" value={step.output_tokens === null ? "-" : String(step.output_tokens)} />
                      <Fact label="Erro" value={step.error_message ?? "-"} />
                    </dl>
                    <CodeBlock value={formatMetadata(step.metadata)} />
                  </div>
                </details>
              ))}
            </div>
          )}
        </AuditSection>

        <AuditSection title="Runs anteriores" defaultOpen={false}>
          {previousRuns.length === 0 ? (
            <StatePanel title="Sem histórico de runs" description="Nenhum run anterior registrado ainda." />
          ) : (
            <div className="grid gap-3">
              {previousRuns.map((run) => (
                <div
                  key={run.id}
                  className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <StatusBadge status={run.status} />
                    <span className="text-sm text-[var(--muted-foreground)]">
                      {formatDateTime(run.created_at)}
                    </span>
                  </div>
                  <dl className="mt-3 grid gap-3 md:grid-cols-4">
                    <Fact label="Rota" value={run.route ?? "-"} />
                    <Fact label="Risco" value={run.risk_level ?? "-"} />
                    <Fact label="Ação" value={run.recommended_action ?? "-"} />
                    <Fact label="Critic agent" value={run.critic_applied ? "Sim" : "Não"} />
                  </dl>
                </div>
              ))}
            </div>
          )}
        </AuditSection>

        <AuditSection title="Histórico de decisões" defaultOpen={false}>
          {decisions.length === 0 ? (
            <StatePanel title="Sem histórico" description="Nenhuma decisão humana registrada ainda." />
          ) : (
            <div className="grid gap-3">
              {decisions.map((decision) => (
                <DecisionAuditItem key={decision.id} decision={decision} runs={runs} />
              ))}
            </div>
          )}
        </AuditSection>

        <AuditSection title="Metadata do comentário" defaultOpen={false}>
          <CodeBlock value={formatMetadata(comment.metadata)} />
        </AuditSection>
      </CardContent>
    </Card>
  );
}

function DecisionAuditItem({
  decision,
  runs,
}: {
  decision: ModerationDecision;
  runs: ModerationRun[];
}) {
  const comparison = getDecisionComparison(decision, runs);

  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4">
      <dl className="grid gap-3 md:grid-cols-3">
        <Fact label="Decisão" value={formatLabel(decision.human_decision)} />
        <Fact label="Run revisado" value={comparison.reviewedRun?.id ?? "Sem análise vinculada"} />
        <Fact
          label="Recomendação IA"
          value={comparison.recommendedAction ? formatLabel(comparison.recommendedAction) : "Sem recomendação vinculada"}
        />
        <Fact label="Ação coincidiu" value={
          comparison.key === "agreement" ? "Sim" : comparison.key === "divergence" ? "Não" : "Não aplicável"
        } />
        <Fact label="Categoria" value={decision.human_category ? formatLabel(decision.human_category) : "-"} />
        <Fact label="Risco" value={decision.human_risk_level ? formatLabel(decision.human_risk_level) : "-"} />
        <Fact label="Decidido em" value={formatDateTime(decision.decided_at)} />
      </dl>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt className="text-sm font-medium text-[var(--muted-foreground)]">{label}</dt>
      <dd className="mt-1 text-sm">{value}</dd>
    </div>
  );
}

function TextBlock({ label, value }: { label: string; value: string }) {
  return (
    <div className="mt-4">
      <p className="text-sm font-medium text-[var(--muted-foreground)]">{label}</p>
      <p className="mt-2 whitespace-pre-wrap text-sm leading-7">{value}</p>
    </div>
  );
}

function CodeBlock({ value }: { value: string }) {
  return (
    <pre className="mt-4 overflow-x-auto rounded-lg bg-[var(--surface)] p-4 text-xs leading-6 text-[var(--foreground)]">
      {value}
    </pre>
  );
}

function AuditSection({
  title,
  defaultOpen,
  children,
}: {
  title: string;
  defaultOpen: boolean;
  children: ReactNode;
}) {
  return (
    <details
      open={defaultOpen}
      className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)]"
    >
      <summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium">
        {title}
      </summary>
      <div className="border-t border-[var(--border)] p-4">{children}</div>
    </details>
  );
}

export function StatePanel({
  title,
  description,
  tone = "default",
}: {
  title: string;
  description: string;
  tone?: "default" | "danger";
}) {
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={`rounded-lg border p-5 ${
        tone === "danger"
          ? "border-[var(--danger-border)] bg-[var(--danger-soft)] text-[var(--danger)]"
          : "border-[var(--border)] bg-[var(--surface-soft)] text-[var(--muted-foreground)]"
      }`}
    >
      <p className="font-medium text-[var(--foreground)]">{title}</p>
      <p className="mt-1 text-sm leading-6">{description}</p>
    </div>
  );
}

function getOperationalRecommendationSummary(latestRun: ModerationRun | null): string {
  if (!latestRun) {
    return "Execute ou consulte uma análise para ver a recomendação antes da decisão final.";
  }

  if (latestRun.ai_justification?.trim()) {
    return latestRun.ai_justification.trim();
  }

  return "A recomendação foi gerada com base nas regras relacionadas e na análise de risco.";
}
