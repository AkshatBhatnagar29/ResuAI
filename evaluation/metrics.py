from __future__ import annotations

from typing import Iterable, Sequence


def _as_bool_list(values: Iterable[bool | int]) -> list[bool]:
    return [bool(value) for value in values]


def compute_confusion_matrix(
    expected: Sequence[bool | int],
    predicted: Sequence[bool | int],
) -> dict[str, int]:
    expected_list = _as_bool_list(expected)
    predicted_list = _as_bool_list(predicted)

    if len(expected_list) != len(predicted_list):
        raise ValueError("expected and predicted lengths must match")

    tp = tn = fp = fn = 0
    for actual, predicted_value in zip(expected_list, predicted_list):
        if actual and predicted_value:
            tp += 1
        elif actual and not predicted_value:
            fn += 1
        elif not actual and predicted_value:
            fp += 1
        else:
            tn += 1

    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn}


def _safe_divide(numerator: float, denominator: float, *, zero_value: float = 0.0) -> float:
    if denominator == 0:
        return zero_value
    return numerator / denominator


def compute_metrics(
    expected: Sequence[bool | int],
    predicted: Sequence[bool | int],
) -> dict[str, float | int]:
    matrix = compute_confusion_matrix(expected, predicted)
    tp = matrix["tp"]
    tn = matrix["tn"]
    fp = matrix["fp"]
    fn = matrix["fn"]
    total_examples = len(expected)

    precision = _safe_divide(tp, tp + fp, zero_value=1.0 if tp == 0 else 0.0)
    recall = _safe_divide(tp, tp + fn, zero_value=1.0 if tp == 0 else 0.0)
    accuracy = _safe_divide(tp + tn, total_examples, zero_value=1.0 if total_examples == 0 else 0.0)
    f1 = _safe_divide(2 * precision * recall, precision + recall, zero_value=1.0 if tp == 0 else 0.0)

    return {
        "accuracy": float(accuracy),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "total_examples": total_examples,
    }
