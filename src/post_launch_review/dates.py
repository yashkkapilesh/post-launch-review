"""Date parsing for PRDs and CSVs: ISO, slashes, month names and quarters. Stdlib only."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4,
    "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
_MON = "|".join(sorted(MONTHS, key=len, reverse=True))

# Matches a date anywhere in prose. Order matters: longest forms first.
DATE_RE = re.compile(
    r"(?P<iso>\b\d{4}-\d{1,2}-\d{1,2}\b)"
    r"|(?P<slash>\b\d{4}/\d{1,2}/\d{1,2}\b)"
    rf"|(?P<mdy>\b(?:{_MON})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b)"
    rf"|(?P<dmy>\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MON})\.?,?\s+\d{{4}}\b)"
    r"|(?P<quarter>\b(?:Q[1-4]\s*(?:FY)?\s*\d{4}|\d{4}\s*-?\s*Q[1-4])\b)"
    rf"|(?P<my>\b(?:end\s+of\s+)?(?:{_MON})\.?\s+\d{{4}}\b)",
    re.IGNORECASE,
)


def _quarter_end(year: int, q: int) -> date:
    month = q * 3
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def _month_end(year: int, month: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def parse_date(text: str) -> date | None:
    """Parse one date written in any of the supported forms; None if it is not a date.

    Quarters and bare months resolve to their last day ("Q4 2026" is 2026-12-31), because a
    deadline written that way means "by the end of".
    """
    s = text.strip().strip("*_`").strip()
    if not s:
        return None
    m = DATE_RE.fullmatch(s) or DATE_RE.search(s)
    if not m:
        return None
    try:
        if m.group("iso"):
            return datetime.strptime(m.group("iso"), "%Y-%m-%d").date()
        if m.group("slash"):
            return datetime.strptime(m.group("slash"), "%Y/%m/%d").date()
        if m.group("mdy") or m.group("dmy"):
            raw = (m.group("mdy") or m.group("dmy")).lower().replace(",", " ").replace(".", " ")
            raw = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", raw)
            parts = raw.split()
            if parts[0].isdigit():
                day, mon, year = parts
            else:
                mon, day, year = parts
            return date(int(year), MONTHS[mon], int(day))
        if m.group("quarter"):
            raw = m.group("quarter").upper().replace("FY", "")
            q = int(re.search(r"Q([1-4])", raw).group(1))  # type: ignore[union-attr]
            year = int(re.search(r"\d{4}", raw).group(0))  # type: ignore[union-attr]
            return _quarter_end(year, q)
        if m.group("my"):
            raw = re.sub(r"(?i)end\s+of\s+", "", m.group("my")).lower().replace(".", " ")
            mon, year = raw.split()
            return _month_end(int(year), MONTHS[mon])
    except (ValueError, KeyError):
        return None
    return None


def parse_day(text: str) -> date:
    """Strict-ish parser for CSV date cells: ISO date or datetime, slashes, month names."""
    s = text.strip()
    if "T" in s[:11] or (" " in s[:11] and len(s) > 10 and s[4] == "-"):
        s = s[:10]
    d = parse_date(s)
    if d is None:
        for fmt in ("%m/%d/%Y", "%d.%m.%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                continue
        raise ValueError(f"not a date: {text!r}")
    return d
