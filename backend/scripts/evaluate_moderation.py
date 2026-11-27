from __future__ import annotations

import argparse
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.evaluation.comparison import (
    run_compare_ablation_evaluation,
    run_compare_all_evaluation,
    run_compare_evaluation,
    run_compare_few_shot_evaluation,
)
from app.evaluation.execution import run_evaluation
from app.evaluation.reporting import (
    format_compare_ablation_report,
    format_compare_all_report,
    format_compare_report,
    format_compare_few_shot_report,
    format_report,
)


DEFAULT_DATASET = (
    BACKEND_ROOT / "app" / "evaluation" / "datasets" / "moderation_eval.json"
)
HOLDOUT_DATASET = (
    BACKEND_ROOT / "app" / "evaluation" / "datasets" / "moderation_holdout_eval.json"
)
BLIND_DATASET = (
    BACKEND_ROOT / "app" / "evaluation" / "datasets" / "moderation_blind_eval.json"
)
SAFETY_DATASET = (
    BACKEND_ROOT
    / "app"
    / "evaluation"
    / "datasets"
    / "moderation_safety_regression_eval.json"
)
ADVERSARIAL_DATASET = (
    BACKEND_ROOT
    / "app"
    / "evaluation"
    / "datasets"
    / "moderation_post_tuning_adversarial_eval.json"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Executa a avaliacao do grafo de moderacao em memoria."
    )
    parser.add_argument(
        "--dataset",
        choices=("main", "holdout", "blind", "safety", "adversarial"),
        default="main",
        help="Seleciona um dataset predefinido. Default: main.",
    )
    parser.add_argument(
        "--dataset-path",
        help="Caminho explicito para um arquivo JSON de dataset de avaliacao.",
    )
    parser.add_argument(
        "--mode",
        choices=(
            "heuristic",
            "llm",
            "few-shot",
            "dynamic-few-shot",
            "dynamic-few-shot-base",
            "dynamic-few-shot-guided",
            "dynamic-few-shot-guardrailed",
            "compare",
            "compare-few-shot",
            "compare-all",
            "compare-ablation",
        ),
        default="heuristic",
        help="Seleciona o modo de avaliacao. Default: heuristic.",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=1,
        help="Executa multiplas rodadas para medir variancia. Default: 1.",
    )
    return parser.parse_args()


def resolve_dataset_path(args: argparse.Namespace) -> Path:
    if args.dataset_path:
        dataset_path = (BACKEND_ROOT / args.dataset_path).resolve()
        if not dataset_path.exists():
            raise FileNotFoundError(
                f"Dataset de avaliacao nao encontrado em --dataset-path: {dataset_path}"
            )
        return dataset_path

    if args.dataset == "holdout":
        return HOLDOUT_DATASET
    if args.dataset == "blind":
        return BLIND_DATASET
    if args.dataset == "safety":
        return SAFETY_DATASET
    if args.dataset == "adversarial":
        return ADVERSARIAL_DATASET
    return DEFAULT_DATASET


def main() -> int:
    args = parse_args()

    try:
        dataset_path = resolve_dataset_path(args)
        if args.mode == "compare":
            summary = run_compare_evaluation(dataset_path, runs=args.runs)
            report = format_compare_report(summary)
        elif args.mode == "compare-few-shot":
            summary = run_compare_few_shot_evaluation(dataset_path, runs=args.runs)
            report = format_compare_few_shot_report(summary)
        elif args.mode == "compare-all":
            summary = run_compare_all_evaluation(dataset_path, runs=args.runs)
            report = format_compare_all_report(summary)
        elif args.mode == "compare-ablation":
            summary = run_compare_ablation_evaluation(dataset_path, runs=args.runs)
            report = format_compare_ablation_report(summary)
        else:
            summary = run_evaluation(dataset_path, mode=args.mode, runs=args.runs)
            report = format_report(summary)
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 1

    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
