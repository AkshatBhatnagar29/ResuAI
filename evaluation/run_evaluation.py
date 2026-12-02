from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluation.evaluator import BASE_RESULT_DIR, DEFAULT_LABEL_PATH, evaluate_all_prompt_versions, evaluate_prompt_version
from evaluation.prompt_versions import DEFAULT_PROMPT_VERSION, get_prompt_versions


def _parse_prompt_choice(value: str | None) -> str:
    if not value:
        return "all"
    if value.lower() == "all":
        return "all"
    return value.lower()


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate prompt versions against human-labeled saved emails.")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--min-id", type=int, default=None)
    parser.add_argument("--max-id", type=int, default=None)
    parser.add_argument("--prompt-version", type=str, default="all", help="v1, v2, v3 or all")
    parser.add_argument("--dry-run", action="store_true", help="Show which labeled emails would be evaluated without sending LLM calls.")
    parser.add_argument("--sleep-between-calls", type=float, default=0.0)
    parser.add_argument("--label-file", type=str, default=str(DEFAULT_LABEL_PATH))
    args = parser.parse_args()

    target = _parse_prompt_choice(args.prompt_version)

    if target == "all":
        result = evaluate_all_prompt_versions(
            limit=args.limit,
            offset=args.offset,
            min_id=args.min_id,
            max_id=args.max_id,
            label_path=args.label_file,
            dry_run=args.dry_run,
            sleep_between_calls=args.sleep_between_calls,
        )
    else:
        result = evaluate_prompt_version(
            prompt_version=target,
            limit=args.limit,
            offset=args.offset,
            min_id=args.min_id,
            max_id=args.max_id,
            label_path=args.label_file,
            dry_run=args.dry_run,
            sleep_between_calls=args.sleep_between_calls,
        )

    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
