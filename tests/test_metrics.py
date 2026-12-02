import pytest

from evaluation.metrics import compute_confusion_matrix, compute_metrics


def test_compute_confusion_matrix_and_metrics():
    expected = [1, 1, 0, 0, 1, 0]
    predicted = [1, 0, 0, 1, 1, 0]

    matrix = compute_confusion_matrix(expected, predicted)
    assert matrix == {
        "tp": 2,
        "tn": 2,
        "fp": 1,
        "fn": 1,
    }

    metrics = compute_metrics(expected, predicted)
    assert metrics["accuracy"] == pytest.approx(0.6666666667)
    assert metrics["precision"] == pytest.approx(0.6666666667)
    assert metrics["recall"] == pytest.approx(0.6666666667)
    assert metrics["f1"] == pytest.approx(0.6666666667)
    assert metrics["total_examples"] == 6


def test_compute_metrics_handles_zero_division():
    metrics = compute_metrics([0, 0], [0, 0])
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["f1"] == 1.0
