import re
from datetime import datetime, timedelta

from dateutil import parser

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|"
    r"aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_NAMED_DATE = re.compile(
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s*(?:of\s+)?{_MONTH}\b"
    rf"|\b{_MONTH}\.?\s*\d{{1,2}}(?:st|nd|rd|th)?\b",
    re.IGNORECASE,
)
_NUMERIC_DATE = re.compile(r"\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}")
_ISO_DATE = re.compile(r"\b\d{4}[/.-]\d{1,2}[/.-]\d{1,2}")
_YEAR = re.compile(r"\b20\d{2}\b|\d{1,2}[/.-]\d{1,2}[/.-]\d{2}\b")
_TIME = re.compile(r"\d{1,2}:\d{2}|\b\d{1,2}\s*[ap]\.?m\b", re.IGNORECASE)


def parse_deadline(
    text: str | None,
    seen_at: datetime | None = None,
) -> datetime:
    """
    Turn a deadline as written in an email into a local (IST) datetime.

    A deadline without a time counts until the end of that day. One without
    a year is taken relative to `seen_at`, when the job was found.
    Raises ValueError when the text holds no usable date.
    """

    if not text:
        raise ValueError("Application deadline not found.")

    error = f"Could not read a date from the deadline '{text}'."

    # Otherwise the fuzzy parser turns "within 5 days" into the 5th.
    if not (_NAMED_DATE.search(text) or _NUMERIC_DATE.search(text)):
        raise ValueError(error)

    seen_at = (seen_at or datetime.now()).replace(tzinfo=None)

    try:
        deadline = parser.parse(
            text.replace("·", " "),
            fuzzy=True,
            # Indian mail writes 05/08/2026 for 5 August. For ISO dates
            # dayfirst would swap the month and day instead.
            dayfirst=not _ISO_DATE.search(text),
            default=datetime(seen_at.year, 1, 1),
        ).replace(tzinfo=None)

        if not _YEAR.search(text) and deadline < seen_at - timedelta(days=90):
            # "5 Jan" in a December email means next January.
            deadline = deadline.replace(year=deadline.year + 1)

    except (ValueError, OverflowError) as e:
        raise ValueError(error) from e

    if not _TIME.search(text):
        deadline = deadline.replace(hour=23, minute=59, second=0)

    return deadline
