import json
from pathlib import Path

from evaluation.label_loader import LabelEntry, load_labeled_rows


def test_label_loader_reads_jsonl(tmp_path):
    file_path = tmp_path / "labels.jsonl"
    file_path.write_text(
        json.dumps({
            "email_id": 10,
            "expected_is_placement": True,
            "label_source": "human",
            "notes": "good",
            "labeled_at": "2026-09-25T00:00:00Z"
        }) + "\n" +
        json.dumps({
            "email_id": 11,
            "expected_is_placement": False,
            "label_source": "human",
            "notes": "not job",
            "labeled_at": "2026-09-25T00:00:00Z"
        }) + "\n",
        encoding="utf-8",
    )

    entries = load_labeled_rows(file_path)
    assert len(entries) == 2
    assert entries[0].email_id == 10
    assert isinstance(entries[0], LabelEntry)
