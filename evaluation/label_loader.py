from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from pydantic import BaseModel, Field


class LabelEntry(BaseModel):
    email_id: int
    expected_is_placement: bool
    label_source: str = "human"
    notes: str = ""
    labeled_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def load_labeled_rows(path: str | Path) -> list[LabelEntry]:
    file_path = Path(path)
    if not file_path.exists():
        return []

    entries: list[LabelEntry] = []
    for line in file_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entries.append(LabelEntry.model_validate_json(line))
    return entries


def load_labeled_index(path: str | Path) -> dict[int, LabelEntry]:
    rows = load_labeled_rows(path)
    return {row.email_id: row for row in rows}


def append_label(path: str | Path, entry: LabelEntry) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("a", encoding="utf-8") as handle:
        handle.write(entry.model_dump_json() + "\n")


def read_label_summary(path: str | Path) -> dict[str, int]:
    rows = load_labeled_rows(path)
    positive = sum(1 for row in rows if row.expected_is_placement)
    negative = sum(1 for row in rows if not row.expected_is_placement)
    return {"positive": positive, "negative": negative, "total": len(rows)}
