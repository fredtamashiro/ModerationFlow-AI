import type {
  HumanDecisionPayload,
  ModerationComment,
  ModerationDecision,
  ModerationRun,
  ModerationStep,
} from "../services/moderationApi";

export type ReviewSnapshot = {
  comment: ModerationComment;
  runs: ModerationRun[];
  decisions: ModerationDecision[];
  latestRunSteps: ModerationStep[];
};

export type ReviewApi = {
  getModerationComment: (id: string) => Promise<ModerationComment>;
  listCommentRuns: (id: string) => Promise<ModerationRun[]>;
  listCommentDecisions: (id: string) => Promise<ModerationDecision[]>;
  listRunSteps: (id: string) => Promise<ModerationStep[]>;
  analyzeModerationComment: (id: string) => Promise<ModerationRun>;
  createHumanDecision: (
    id: string,
    payload: HumanDecisionPayload,
  ) => Promise<ModerationDecision>;
};

export async function loadReviewSnapshot(
  commentId: string,
  api: Pick<
    ReviewApi,
    "getModerationComment" | "listCommentRuns" | "listCommentDecisions" | "listRunSteps"
  >,
): Promise<ReviewSnapshot> {
  const [comment, runs, decisions] = await Promise.all([
    api.getModerationComment(commentId),
    api.listCommentRuns(commentId),
    api.listCommentDecisions(commentId),
  ]);
  const sortedRuns = [...runs].sort(
    (left, right) =>
      new Date(right.created_at).getTime() - new Date(left.created_at).getTime(),
  );
  const sortedDecisions = [...decisions].sort(
    (left, right) =>
      new Date(right.decided_at).getTime() - new Date(left.decided_at).getTime(),
  );
  const latestRunSteps = sortedRuns[0] ? await api.listRunSteps(sortedRuns[0].id) : [];

  return { comment, runs: sortedRuns, decisions: sortedDecisions, latestRunSteps };
}

export async function analyzeAndRefresh(
  commentId: string,
  api: ReviewApi,
): Promise<{ run: ModerationRun; snapshot: ReviewSnapshot | null }> {
  const run = await api.analyzeModerationComment(commentId);
  try {
    return { run, snapshot: await loadReviewSnapshot(commentId, api) };
  } catch {
    return { run, snapshot: null };
  }
}

export async function saveDecisionAndRefresh(
  commentId: string,
  payload: HumanDecisionPayload,
  api: ReviewApi,
): Promise<{ decision: ModerationDecision; snapshot: ReviewSnapshot | null }> {
  const decision = await api.createHumanDecision(commentId, payload);
  try {
    return { decision, snapshot: await loadReviewSnapshot(commentId, api) };
  } catch {
    return { decision, snapshot: null };
  }
}
