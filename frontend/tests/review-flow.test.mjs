import assert from "node:assert/strict";
import test from "node:test";

import { getDecisionComparison, getReviewableRunId } from "../lib/review-comparison.ts";
import {
  analyzeAndRefresh,
  loadReviewSnapshot,
  saveDecisionAndRefresh,
} from "../lib/review-data.ts";

const olderRun = {
  id: "run-older",
  status: "waiting_human_review",
  recommended_action: "remove",
  created_at: "2026-01-01T10:00:00Z",
};
const newerRun = {
  id: "run-newer",
  status: "waiting_human_review",
  recommended_action: "approve",
  created_at: "2026-01-02T10:00:00Z",
};
const linkedDecision = {
  id: "decision-older",
  run_id: olderRun.id,
  ai_recommendation: "remove",
  human_decision: "remove",
  decided_at: "2026-01-01T11:00:00Z",
};

function fakeApi(overrides = {}) {
  return {
    getModerationComment: async () => ({ id: "comment-1", content: "Synthetic comment" }),
    listCommentRuns: async () => [olderRun, newerRun],
    listCommentDecisions: async () => [linkedDecision],
    listRunSteps: async () => [{ id: "step-1" }],
    analyzeModerationComment: async () => newerRun,
    createHumanDecision: async () => linkedDecision,
    ...overrides,
  };
}

test("a later run never changes an earlier decision comparison", () => {
  const comparison = getDecisionComparison(linkedDecision, [newerRun, olderRun]);
  assert.equal(comparison.key, "agreement");
  assert.equal(comparison.reviewedRun?.id, olderRun.id);
  assert.equal(comparison.recommendedAction, "remove");

  const divergence = getDecisionComparison(
    { ...linkedDecision, human_decision: "approve" },
    [newerRun, olderRun],
  );
  assert.equal(divergence.key, "divergence");
  assert.equal(divergence.recommendedAction, "remove");
});

test("human-only and missing linked runs have no invented AI result", () => {
  const humanOnly = getDecisionComparison(
    { ...linkedDecision, run_id: null, ai_recommendation: "approve" },
    [newerRun, olderRun],
  );
  assert.equal(humanOnly.key, "not_applicable");
  assert.equal(humanOnly.recommendedAction, null);
  assert.equal(humanOnly.reviewedRun, null);

  const missingRun = getDecisionComparison(
    { ...linkedDecision, run_id: "run-unavailable" },
    [newerRun, olderRun],
  );
  assert.equal(missingRun.key, "not_applicable");
  assert.equal(missingRun.recommendedAction, null);
  assert.equal(getDecisionComparison(null, [newerRun]).key, "pending");
});

test("a linked escalation without comparable action is not agreement", () => {
  const run = { ...olderRun, recommended_action: "needs_human_review" };
  const comparison = getDecisionComparison(linkedDecision, [run]);
  assert.equal(comparison.key, "not_applicable");
  assert.equal(comparison.reviewedRun?.id, olderRun.id);
});

test("only a completed reviewable run is sent with a new decision", () => {
  assert.equal(getReviewableRunId(newerRun), newerRun.id);
  assert.equal(getReviewableRunId({ ...newerRun, status: "completed" }), newerRun.id);
  assert.equal(getReviewableRunId({ ...newerRun, status: "failed" }), null);
  assert.equal(getReviewableRunId(null), null);
});

test("loading returns one sorted snapshot and steps for the latest run", async () => {
  const requestedSteps = [];
  const snapshot = await loadReviewSnapshot("comment-1", fakeApi({
    listCommentDecisions: async () => [
      linkedDecision,
      { ...linkedDecision, id: "decision-newer", decided_at: "2026-01-03T11:00:00Z" },
    ],
    listRunSteps: async (runId) => {
      requestedSteps.push(runId);
      return [{ id: "step-newer" }];
    },
  }));
  assert.deepEqual(snapshot.runs.map((run) => run.id), ["run-newer", "run-older"]);
  assert.deepEqual(snapshot.decisions.map((decision) => decision.id), ["decision-newer", "decision-older"]);
  assert.deepEqual(requestedSteps, ["run-newer"]);
  assert.equal(snapshot.latestRunSteps[0].id, "step-newer");
});

test("a failed load rejects instead of returning a partial snapshot", async () => {
  await assert.rejects(
    loadReviewSnapshot("comment-1", fakeApi({
      listCommentDecisions: async () => { throw new Error("decisions unavailable"); },
    })),
    /decisions unavailable/,
  );
});

test("analysis success and refresh failure remain distinct outcomes", async () => {
  const result = await analyzeAndRefresh("comment-1", fakeApi({
    listCommentRuns: async () => { throw new Error("reload failed"); },
  }));
  assert.equal(result.run.id, newerRun.id);
  assert.equal(result.snapshot, null);

  await assert.rejects(
    analyzeAndRefresh("comment-1", fakeApi({
      analyzeModerationComment: async () => { throw new Error("analysis failed"); },
    })),
    /analysis failed/,
  );
});

test("review submission keeps the selected run and separates save from refresh failures", async () => {
  const payload = {
    human_decision: "remove",
    reviewed_run_id: olderRun.id,
    human_category: null,
    human_risk_level: null,
    moderator_note: "Synthetic note",
    final_content: null,
    metadata: {},
  };
  let submittedPayload = null;
  const saved = await saveDecisionAndRefresh("comment-1", payload, fakeApi({
    createHumanDecision: async (_id, body) => {
      submittedPayload = body;
      return linkedDecision;
    },
  }));
  assert.deepEqual(submittedPayload, payload);
  assert.equal(saved.snapshot?.decisions[0].run_id, olderRun.id);

  const reloadFailed = await saveDecisionAndRefresh("comment-1", payload, fakeApi({
    listRunSteps: async () => { throw new Error("reload failed"); },
  }));
  assert.equal(reloadFailed.decision.id, linkedDecision.id);
  assert.equal(reloadFailed.snapshot, null);

  await assert.rejects(
    saveDecisionAndRefresh("comment-1", payload, fakeApi({
      createHumanDecision: async () => { throw new Error("save failed"); },
    })),
    /save failed/,
  );
});
