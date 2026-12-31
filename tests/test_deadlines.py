from datetime import datetime

import pytest

from app.services.deadlines import parse_deadline

SEEN = datetime(2026, 9, 20)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("30 July 2026", datetime(2026, 7, 30, 23, 59)),
        ("26 Sept, 9 am", datetime(2026, 9, 26, 9, 0)),
        ("26 Sept · 11:59 PM", datetime(2026, 9, 26, 23, 59)),
        ("Apply by September 26th", datetime(2026, 9, 26, 23, 59)),
        ("05/08/2026", datetime(2026, 8, 5, 23, 59)),
        ("2026-08-05", datetime(2026, 8, 5, 23, 59)),
        ("2026-08-05T17:00:00+05:30", datetime(2026, 8, 5, 17, 0)),
        ("5 Jan", datetime(2027, 1, 5, 23, 59)),
    ],
)
def test_reads_dates_as_written_in_placement_mail(text, expected):
    assert parse_deadline(text, SEEN) == expected


@pytest.mark.parametrize("text", [None, "", "ASAP", "within 5 days", "31 Feb 2026"])
def test_rejects_text_without_a_real_date(text):
    with pytest.raises(ValueError):
        parse_deadline(text, SEEN)
