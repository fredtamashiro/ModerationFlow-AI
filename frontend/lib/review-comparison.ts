import type { ModerationDecision, ModerationRun } from "../services/moderationApi";

export type RecommendationComparison = {
  key: "agreement" | "divergence" | "pending" | "not_applicable";
  label: string;
  description: string;
  reviewedRun: ModerationRun | null;
  recommendedAction: string | null;
};

export function getReviewableRunId(run: ModerationRun | null): string | null {
  return run?.status === "waiting_human_review" || run?.status === "completed"
    ? run.id
    : null;
}

export function getDecisionComparison(
  decision: ModerationDecision | null,
  runs: readonly ModerationRun[],
): RecommendationComparison {
  if (!decision) {
    return {
      key: "pending",
      label: "Pendente",
      description: "Ainda falta a decisão humana.",
      reviewedRun: null,
      recommendedAction: null,
    };
  }

  if (!decision.run_id) {
    return {
      key: "not_applicable",
      label: "Decisão sem análise vinculada",
      description: "Esta decisão foi registrada sem um run selecionado.",
      reviewedRun: null,
      recommendedAction: null,
    };
  }

  const reviewedRun = runs.find((run) => run.id === decision.run_id) ?? null;
  if (!reviewedRun) {
    return {
      key: "not_applicable",
      label: "Análise vinculada indisponível",
      description: "O run associado a esta decisão não está disponível na lista carregada.",
      reviewedRun: null,
      recommendedAction: null,
    };
  }

  const recommendedAction = reviewedRun.recommended_action;
  if (!recommendedAction || recommendedAction === "needs_human_review") {
    return {
      key: "not_applicable",
      label: "Não aplicável",
      description: "A análise vinculada não sugeriu uma ação comparável.",
      reviewedRun,
      recommendedAction,
    };
  }

  const agreement = recommendedAction === decision.human_decision;
  return {
    key: agreement ? "agreement" : "divergence",
    label: agreement ? "Concordância" : "Divergência",
    description: agreement
      ? "A decisão humana confirmou a ação recomendada pela análise vinculada."
      : "O moderador escolheu uma ação diferente da análise vinculada.",
    reviewedRun,
    recommendedAction,
  };
}
