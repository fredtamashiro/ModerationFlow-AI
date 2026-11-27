"""Run the moderation graph and persist a reviewable result or safe failure."""

import logging
from time import perf_counter

from app.config import get_settings
from app.moderation.errors import AnalysisFailed, SAFE_ANALYSIS_ERROR
from app.moderation.graph import moderation_graph
from app.moderation.persistence import guidelines, run_lifecycle, runs
from app.moderation.queries import get_comment
from app.observability.langfuse import finish, observe


logger = logging.getLogger(__name__)


def analyze_comment(comment_id: str) -> dict:
    comment = get_comment(comment_id)
    run_id: str | None = None
    started_at = perf_counter()
    with observe(
        "moderation.analyze",
        metadata={"comment_chars": len(comment["content"]), "environment": get_settings().app_env},
    ) as span:
        try:
            run = run_lifecycle.create_moderation_run(comment_id)
            run_id = str(run["id"])
            available_guidelines = guidelines.list_guidelines_for_analysis()
            initial_state = {
                "comment_id": comment_id,
                "comment_content": comment["content"],
                "author_name": comment["author_name"],
                "course_name": comment["course_name"],
                "lesson_name": comment["lesson_name"],
                "run_id": run_id,
                "available_guidelines": [
                    {**guideline, "id": str(guideline["id"])}
                    for guideline in available_guidelines
                ],
                "steps": [],
                "errors": [],
                "metadata": comment.get("metadata", {}),
            }

            final_state = moderation_graph.invoke(initial_state)
            run_lifecycle.complete_moderation_run(
                run_id=run_id,
                comment_id=comment_id,
                graph_state=final_state,
            )
            completed_run = runs.get_moderation_run_by_id(run_id)
            if not completed_run:
                raise RuntimeError("Completed moderation run could not be loaded")
        except Exception as error:
            finish(span, started_at, "failure", metadata={"error_category": type(error).__name__})
            logger.error(
                "Falha ao executar grafo de moderacao: error_type=%s",
                type(error).__name__,
            )
            if run_id:
                try:
                    run_lifecycle.fail_moderation_run(
                        run_id=run_id,
                        comment_id=comment_id,
                        error_message=SAFE_ANALYSIS_ERROR,
                    )
                except Exception as persistence_error:
                    logger.error(
                        "Falha ao persistir fallback do grafo: error_type=%s",
                        type(persistence_error).__name__,
                    )
            raise AnalysisFailed() from error

        finish(span, started_at, "success", metadata={
            "route": final_state.get("route", "unknown"),
            "risk_level": final_state.get("risk_level", "unknown"),
            "recommended_action": final_state.get("recommended_action", "needs_human_review"),
            "critic_applied": bool(final_state.get("critic_applied")),
            "requires_human_review": bool(final_state.get("requires_human_review", True)),
        })
        return completed_run
