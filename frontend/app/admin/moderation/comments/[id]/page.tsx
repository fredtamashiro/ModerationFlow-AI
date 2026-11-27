"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";

import { AdminPageShell } from "@/components/admin/admin-page-shell";
import { AdminModerationNav } from "@/components/moderation/admin-moderation-nav";
import {
  AiRecommendationCard,
  AuditCard,
  HumanDecisionCard,
  OriginalCommentCard,
  StatePanel,
} from "@/components/moderation/review-sections";
import { getDecisionComparison } from "@/lib/review-comparison";
import { analyzeAndRefresh, loadReviewSnapshot, type ReviewSnapshot } from "@/lib/review-data";
import * as moderationApi from "@/services/moderationApi";
import type { ModerationRun } from "@/services/moderationApi";

export default function CommentDetailPage() {
  return (
    <AdminPageShell
      title="Revisão de comentário"
      description="Revise o comentário, consulte a recomendação da IA e registre a decisão humana final."
    >
      <CommentDetailContent />
    </AdminPageShell>
  );
}

function CommentDetailContent() {
  const params = useParams<{ id: string }>();
  const commentId = typeof params.id === "string" ? params.id : "";
  const [snapshot, setSnapshot] = useState<ReviewSnapshot | null>(null);
  const [latestDetailedRun, setLatestDetailedRun] = useState<ModerationRun | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [analysisErrorMessage, setAnalysisErrorMessage] = useState("");
  const [analysisSuccessMessage, setAnalysisSuccessMessage] = useState("");
  const [isReviewStale, setIsReviewStale] = useState(false);

  const comment = snapshot?.comment ?? null;
  const runs = snapshot?.runs ?? [];
  const decisions = snapshot?.decisions ?? [];
  const latestRunSteps = snapshot?.latestRunSteps ?? [];
  const latestRunSummary = runs[0] ?? null;
  const latestRun =
    latestDetailedRun && latestRunSummary && latestDetailedRun.id === latestRunSummary.id
      ? { ...latestRunSummary, ...latestDetailedRun }
      : latestRunSummary;
  const previousRuns = runs.slice(1);
  const latestDecision = decisions[0] ?? null;
  const comparison = getDecisionComparison(latestDecision, runs);

  useEffect(() => {
    if (!commentId) {
      return;
    }

    let isMounted = true;

    async function loadPageData() {
      try {
        setIsLoading(true);
        setErrorMessage("");
        setSnapshot(null);
        const nextSnapshot = await loadReviewSnapshot(commentId, moderationApi);
        if (isMounted) {
          setSnapshot(nextSnapshot);
          setLatestDetailedRun(null);
          setIsReviewStale(false);
        }
      } catch (error) {
        if (!isMounted) {
          return;
        }

        setErrorMessage(
          error instanceof Error
            ? error.message
            : "Não foi possível carregar o comentário de moderação.",
        );
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    void loadPageData();

    return () => {
      isMounted = false;
    };
  }, [commentId]);

  async function handleAnalyze() {
    if (!commentId || isAnalyzing) {
      return;
    }

    try {
      setIsAnalyzing(true);
      setAnalysisErrorMessage("");
      setAnalysisSuccessMessage("");

      const result = await analyzeAndRefresh(commentId, moderationApi);
      setLatestDetailedRun(result.run);
      if (result.snapshot) {
        setSnapshot(result.snapshot);
        setIsReviewStale(false);
      } else {
        setIsReviewStale(true);
        setAnalysisErrorMessage("A análise foi salva, mas a tela não pôde ser atualizada. Recarregue a página.");
      }
      setAnalysisSuccessMessage(
        "Análise concluída. Revise a recomendação antes de registrar a decisão humana.",
      );
    } catch (error) {
      setAnalysisErrorMessage(
        error instanceof Error
          ? error.message
          : "Não foi possível executar a análise de moderação.",
      );
    } finally {
      setIsAnalyzing(false);
    }
  }

  return (
    <div className="grid gap-6">
      <AdminModerationNav auditHref="#audit" />

      <Link
        href="/admin/moderation"
        className="text-sm font-medium text-[var(--accent-secondary)] transition hover:opacity-80"
      >
        Voltar para a fila
      </Link>

      {isLoading ? (
        <StatePanel title="Carregando comentário" description="Buscando comentário, runs e decisões." />
      ) : null}

      {!isLoading && errorMessage ? (
        <StatePanel title="Erro ao carregar" description={errorMessage} tone="danger" />
      ) : null}

      {!isLoading && !errorMessage && comment ? (
        <>
          <OriginalCommentCard comment={comment} />

          <AiRecommendationCard
            latestRun={latestRun}
            isAnalyzing={isAnalyzing}
            analysisErrorMessage={analysisErrorMessage}
            analysisSuccessMessage={analysisSuccessMessage}
            onAnalyze={handleAnalyze}
          />

          <HumanDecisionCard
            commentId={commentId}
            latestRun={latestRun}
            latestDecision={latestDecision}
            comparison={comparison}
            onSaved={setSnapshot}
            reviewUnavailable={isReviewStale}
          />

          <AuditCard
            comment={comment}
            latestRun={latestRun}
            previousRuns={previousRuns}
            latestRunSteps={latestRunSteps}
            decisions={decisions}
            runs={runs}
          />
        </>
      ) : null}
    </div>
  );
}
