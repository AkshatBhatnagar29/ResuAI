from __future__ import annotations

import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from app.schemas.email_classification import EmailClassification
from app.services.groq import GroqService
from evaluation.dataset_loader import load_email_rows
from evaluation.label_loader import LabelEntry, load_labeled_index
from evaluation.metrics import compute_confusion_matrix, compute_metrics
from evaluation.prompt_versions import get_prompt_version, get_prompt_versions


BASE_RESULT_DIR = Path(__file__).resolve().parent.parent / "results"
DEFAULT_LABEL_PATH = Path(__file__).resolve().parent / "data" / "labeled_emails.jsonl"


def _safe_parse_payload(content: str) -> EmailClassification:
    parser = GroqService()
    try:
        return parser.parser.parse(content)
    except Exception:
        extracted = parser._extract_json(content)
        if not extracted:
            raise ValueError(f"Invalid LLM output: {content[:400]}")
        return parser.parser.parse(extracted)


def _model_name() -> str:
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def _build_prompt_system(prompt_version: str) -> str:
    return get_prompt_version(prompt_version)["text"]


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "email_id",
        "prompt_version",
        "expected",
        "predicted",
        "correct",
        "confidence",
        "error_type",
        "subject",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def evaluate_prompt_version(
    *,
    prompt_version: str,
    limit: int = 30,
    offset: int = 0,
    min_id: int | None = None,
    max_id: int | None = None,
    label_path: str | Path = DEFAULT_LABEL_PATH,
    dry_run: bool = False,
    sleep_between_calls: float = 0.0,
    write_output: bool = True,
) -> dict[str, Any]:
    labels = load_labeled_index(label_path)
    if not labels:
        raise FileNotFoundError(
            "No labeled examples were found. Run: python -m evaluation.label_emails"
        )

    rows = load_email_rows(limit=limit, offset=offset, min_id=min_id, max_id=max_id)
    labeled_rows = [row for row in rows if row.id in labels]

    if dry_run:
        return {
            "prompt_version": prompt_version,
            "dry_run": True,
            "selected_email_ids": [row.id for row in labeled_rows],
            "total_examples": len(labeled_rows),
            "label_file": str(label_path),
        }

    llm = GroqService()
    total_expected = []
    total_predicted = []
    result_rows = []
    misclassified = []
    invalid_count = 0
    api_error_count = 0
    successful_calls = 0

    for row in labeled_rows:
        label = labels[row.id]
        expected = bool(label.expected_is_placement)
        total_expected.append(expected)
        prompt_text = _build_prompt_system(prompt_version)

        try:
            result = llm.classify_email(
                subject=row.subject or "",
                sender=row.sender or "",
                body=row.body or "",
            )
            prediction = bool(result.is_placement)
            confidence = float(result.confidence)
            total_predicted.append(prediction)
            correct = prediction == expected
            successful_calls += 1

            if prediction == expected:
                error_type = ""
            elif prediction and not expected:
                error_type = "False Positive"
            elif not prediction and expected:
                error_type = "False Negative"
            else:
                error_type = ""

            result_rows.append(
                {
                    "email_id": row.id,
                    "prompt_version": prompt_version,
                    "expected": int(expected),
                    "predicted": int(prediction),
                    "correct": int(correct),
                    "confidence": confidence,
                    "error_type": error_type,
                    "subject": row.subject or "",
                }
            )

            if not correct:
                misclassified.append(
                    {
                        "email_id": row.id,
                        "subject": row.subject or "",
                        "expected": expected,
                        "predicted": prediction,
                        "confidence": confidence,
                        "prompt_version": prompt_version,
                        "error_type": error_type,
                    }
                )

            if sleep_between_calls > 0:
                time.sleep(sleep_between_calls)

        except ValueError as exc:
            invalid_count += 1
            total_predicted.append(None)
            result_rows.append(
                {
                    "email_id": row.id,
                    "prompt_version": prompt_version,
                    "expected": int(expected),
                    "predicted": "",
                    "correct": 0,
                    "confidence": "",
                    "error_type": "Invalid Output",
                    "subject": row.subject or "",
                }
            )
            misclassified.append(
                {
                    "email_id": row.id,
                    "subject": row.subject or "",
                    "expected": expected,
                    "predicted": None,
                    "confidence": None,
                    "prompt_version": prompt_version,
                    "error_type": "Invalid Output",
                }
            )
        except Exception as exc:
            api_error_count += 1
            total_predicted.append(None)
            result_rows.append(
                {
                    "email_id": row.id,
                    "prompt_version": prompt_version,
                    "expected": int(expected),
                    "predicted": "",
                    "correct": 0,
                    "confidence": "",
                    "error_type": "API/Execution Error",
                    "subject": row.subject or "",
                }
            )
            misclassified.append(
                {
                    "email_id": row.id,
                    "subject": row.subject or "",
                    "expected": expected,
                    "predicted": None,
                    "confidence": None,
                    "prompt_version": prompt_version,
                    "error_type": "API/Execution Error",
                }
            )

    valid_expected = [int(value) for value in total_expected if value is not None]
    valid_predicted = [int(pred) for pred in total_predicted if pred is not None]

    if len(valid_predicted) != len(valid_expected):
        valid_expected = []
        valid_predicted = []
        for row in result_rows:
            if row["predicted"] not in ("", None):
                valid_predicted.append(int(row["predicted"]))
                valid_expected.append(int(row["expected"]))

    metrics = compute_metrics(valid_expected, valid_predicted) if valid_expected else {
        "accuracy": 0.0,
        "precision": 0.0,
        "recall": 0.0,
        "f1": 0.0,
        "tp": 0,
        "tn": 0,
        "fp": 0,
        "fn": 0,
        "total_examples": len(result_rows),
    }

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "prompt_version": prompt_version,
        "dataset_email_ids": [row.id for row in labeled_rows],
        "model": _model_name(),
        "total_examples": len(labeled_rows),
        "positive_examples": sum(1 for row in labeled_rows if bool(labels[row.id].expected_is_placement)),
        "negative_examples": sum(1 for row in labeled_rows if not bool(labels[row.id].expected_is_placement)),
        "successful_llm_calls": successful_calls,
        "invalid_outputs": invalid_count,
        "api_failures": api_error_count,
        "metrics": metrics,
        "confusion_matrix": compute_confusion_matrix(valid_expected, valid_predicted),
        "result_rows": result_rows,
        "misclassified": misclassified,
    }

    if write_output:
        result_dir = BASE_RESULT_DIR
        result_dir.mkdir(parents=True, exist_ok=True)
        csv_path = result_dir / "prompt_evaluation_results.csv"
        _write_csv(csv_path, result_rows)
        _write_json(result_dir / "prompt_evaluation.json", payload)
        _write_json(result_dir / "misclassified_examples.json", misclassified)

    return payload


def evaluate_all_prompt_versions(
    *,
    limit: int = 30,
    offset: int = 0,
    min_id: int | None = None,
    max_id: int | None = None,
    label_path: str | Path = DEFAULT_LABEL_PATH,
    dry_run: bool = False,
    sleep_between_calls: float = 0.0,
) -> dict[str, Any]:
    versions = get_prompt_versions()
    records: dict[str, Any] = {}
    all_rows: list[dict[str, Any]] = []
    all_misclassified: list[dict[str, Any]] = []
    dataset_size = None

    for version_name in versions:
        payload = evaluate_prompt_version(
            prompt_version=version_name,
            limit=limit,
            offset=offset,
            min_id=min_id,
            max_id=max_id,
            label_path=label_path,
            dry_run=dry_run,
            sleep_between_calls=sleep_between_calls,
            write_output=False,
        )
        records[version_name] = payload
        all_rows.extend(payload.get("result_rows", []))
        all_misclassified.extend(payload.get("misclassified", []))
        if dataset_size is None:
            dataset_size = payload.get("total_examples", 0)

    result_dir = BASE_RESULT_DIR
    result_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(result_dir / "prompt_evaluation_results.csv", all_rows)
    _write_json(
        result_dir / "prompt_evaluation.json",
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "model": _model_name(),
            "dataset_size": dataset_size,
            "prompt_versions": records,
        },
    )
    _write_json(result_dir / "misclassified_examples.json", all_misclassified)

    report_path = result_dir / "prompt_evaluation_report.md"
    report_lines = [
        "# Prompt Evaluation Report",
        "",
        f"- Evaluation date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S %Z')}",
        f"- Model: {_model_name()}",
        f"- Number of emails evaluated: {dataset_size}",
        f"- Number of positive examples: {sum(int(record.get('positive_examples', 0)) for record in records.values()) // len(records)}",
        f"- Number of negative examples: {sum(int(record.get('negative_examples', 0)) for record in records.values()) // len(records)}",
        "",
        "## Prompt comparison",
        "",
        "| Version | Description | Accuracy | Precision | Recall | F1 |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]

    for version_name, payload in records.items():
        metrics = payload.get("metrics", {})
        desc = get_prompt_version(version_name)["description"]
        report_lines.append(
            f"| {version_name} | {desc} | {metrics.get('accuracy', 0.0):.3f} | {metrics.get('precision', 0.0):.3f} | {metrics.get('recall', 0.0):.3f} | {metrics.get('f1', 0.0):.3f} |"
        )

    report_lines.extend([
        "",
        "## Notes",
        "",
        "- This framework reads existing emails from the production database and never writes back to the `emails` table.",
        "- Ground-truth labels come from a separate human-labeled JSONL file instead of the model output itself.",
        "- Precision matters because false positives push non-placement emails into the downstream workflow.",
        "- Recall matters because false negatives may cause missed placement opportunities.",
    ])

    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    return {"versions": records, "report_path": str(report_path), "dataset_size": dataset_size, "rows": all_rows, "misclassified": all_misclassified}
