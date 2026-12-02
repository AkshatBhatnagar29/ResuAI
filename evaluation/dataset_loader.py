from __future__ import annotations

from datetime import datetime
from typing import Optional

from app.database.session import SessionLocal
from app.models.emails import Email


def load_email_rows(
    *,
    limit: Optional[int] = 30,
    offset: int = 0,
    min_id: Optional[int] = None,
    max_id: Optional[int] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> list[Email]:
    """Read-only query for saved emails. Never mutates the live records."""

    db = SessionLocal()
    try:
        query = db.query(Email)

        if min_id is not None:
            query = query.filter(Email.id >= min_id)
        if max_id is not None:
            query = query.filter(Email.id <= max_id)
        if start_date is not None:
            query = query.filter(Email.received_time >= start_date)
        if end_date is not None:
            query = query.filter(Email.received_time <= end_date)

        query = query.order_by(Email.id.asc())
        query = query.offset(offset)
        if limit is not None:
            query = query.limit(limit)

        return query.all()
    finally:
        close = getattr(db, "close", None)
        if callable(close):
            close()
