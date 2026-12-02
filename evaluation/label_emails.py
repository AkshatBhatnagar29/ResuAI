from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from evaluation.dataset_loader import load_email_rows
from evaluation.label_loader import LabelEntry, append_label, load_labeled_index

DEFAULT_LABEL_PATH = Path(__file__).resolve().parent / "data" / "labeled_emails.jsonl"


def _prompt_for_label(email) -> str:
    print("\n" + "=" * 80)
    print(f"Email ID: {email.id}")
    print(f"Subject: {email.subject or '(no subject)'}")
    print(f"Sender: {email.sender or '(unknown sender)'}")
    print("Body preview:")
    body = (email.body or "")
    preview = body if len(body) <= 2000 else body[:2000] + "\n...[TRUNCATED]"
    print(preview)
    print("=" * 80)
    return input("Label [1=placement, 0=not placement, s=skip/uncertain]: ").strip().lower()


def main() -> None:
    parser = argparse.ArgumentParser(description="Label saved emails for evaluation without altering production records.")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--min-id", type=int, default=None)
    parser.add_argument("--max-id", type=int, default=None)
    parser.add_argument("--label-file", type=str, default=str(DEFAULT_LABEL_PATH))
    args = parser.parse_args()

    label_file = Path(args.label_file)
    existing = load_labeled_index(label_file)
    rows = load_email_rows(limit=args.limit, offset=args.offset, min_id=args.min_id, max_id=args.max_id)

    for email in rows:
        if email.id in existing:
            print(f"Skipping already labeled email {email.id}")
            continue

        choice = _prompt_for_label(email)
        if choice in {"s", "skip", "u", "uncertain"}:
            print(f"Skipped email {email.id}")
            continue

        if choice not in {"0", "1"}:
            print("Invalid choice. Use 1, 0, or s.")
            continue

        entry = LabelEntry(
            email_id=email.id,
            expected_is_placement=choice == "1",
            label_source="human",
            notes="",
            labeled_at=datetime.now(timezone.utc).isoformat(),
        )
        append_label(label_file, entry)
        print(f"Saved label for email {email.id}: {entry.expected_is_placement}")

    print(f"Labels stored in {label_file}")


if __name__ == "__main__":
    main()
