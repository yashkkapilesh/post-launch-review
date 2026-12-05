"""Read the daily metrics CSV (wide or long) and the optional feedback CSV.

Wide:  date,repeat_rate_30d,checkout_seconds,...      one column per metric
Long:  date,metric,value                              one row per metric per day

Feedback: date,text[,rating]  (headers matched loosely: comment, feedback, body, message,
review, score, stars...). Untrusted input: size and row caps, no evaluation of any kind.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date
from pathlib import Path

from .dates import parse_day
from .models import Comment, Feedback, Metrics

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 100_000
MAX_CELL = 4000

DATE_HEADERS = ("date", "day", "ds", "timestamp", "time", "created_at", "created", "submitted",
                "submitted_at", "period")
TEXT_HEADERS = ("text", "comment", "comments", "feedback", "body", "message", "review",
                "verbatim", "response", "content", "note", "notes")
RATING_HEADERS = ("rating", "score", "stars", "csat", "nps", "rating_1_5")


class InputError(ValueError):
    """A file that cannot be used at all (missing, too large, no usable columns)."""


def norm(header: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", header.strip().lower()).strip("_")


def parse_number(raw: str) -> float | None:
    s = raw.strip().replace(",", "").replace("_", "").replace("−", "-")
    if not s or s.lower() in ("na", "n/a", "null", "none", "-", "nan"):
        return None
    s = s.rstrip("%").strip()
    mult = 1.0
    if s[-1:].lower() == "k":
        mult, s = 1000.0, s[:-1]
    elif s[-1:].lower() == "m":
        mult, s = 1_000_000.0, s[:-1]
    value = float(s) * mult
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError(raw)
    return value  # "22%" stays 22 (percent units)


def _read_text(path: str | Path) -> str:
    p = Path(path)
    if not p.is_file():
        raise InputError(f"{path}: no such file")
    if p.stat().st_size > MAX_BYTES:
        raise InputError(f"{path}: larger than {MAX_BYTES // (1024 * 1024)} MiB")
    return p.read_bytes().decode("utf-8-sig", errors="replace")


def _rows(text: str) -> tuple[list[str], list[list[str]]]:
    sample = text[:4096]
    delim = ","
    try:
        delim = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        pass
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows = []
    header: list[str] = []
    for i, row in enumerate(reader):
        if i > MAX_ROWS:
            break
        if not header:
            if any(c.strip() for c in row):
                header = [norm(c) or f"col{j}" for j, c in enumerate(row)]
            continue
        rows.append([c[:MAX_CELL] for c in row])
    if not header:
        raise InputError("empty file")
    return header, rows


def _find(header: list[str], names: tuple[str, ...]) -> int | None:
    for n in names:
        if n in header:
            return header.index(n)
    for i, h in enumerate(header):
        if any(h.startswith(n) or h.endswith("_" + n) for n in names):
            return i
    return None


def parse_metrics_text(text: str, source: str = "metrics.csv") -> Metrics:
    header, rows = _rows(text)
    i_date = _find(header, DATE_HEADERS)
    if i_date is None:
        i_date = 0
    warnings: list[str] = []
    series: dict[str, dict[date, float]] = {}
    long = "metric" in header and "value" in header
    bad = 0
    for lineno, row in enumerate(rows, 2):
        if not any(c.strip() for c in row):
            continue
        try:
            day = parse_day(row[i_date])
        except (ValueError, IndexError):
            bad += 1
            if bad <= 5:
                warnings.append(f"{source}:{lineno}: unreadable date, row skipped")
            continue
        if long:
            name_i, val_i = header.index("metric"), header.index("value")
            if max(name_i, val_i) >= len(row):
                continue
            name = norm(row[name_i])
            try:
                v = parse_number(row[val_i])
            except ValueError:
                v = None
            if name and v is not None:
                series.setdefault(name, {})[day] = v
            continue
        for j, h in enumerate(header):
            if j == i_date or j >= len(row):
                continue
            try:
                v = parse_number(row[j])
            except ValueError:
                continue
            if v is not None:
                series.setdefault(h, {})[day] = v
    if bad > 5:
        warnings.append(f"{source}: {bad - 5} more rows with unreadable dates skipped")
    series = {k: dict(sorted(v.items())) for k, v in series.items() if v}
    if not series:
        raise InputError(f"{source}: no numeric metric columns with dates")
    return Metrics(series=series, source=source, warnings=warnings)


def load_metrics(path: str | Path) -> Metrics:
    return parse_metrics_text(_read_text(path), Path(path).name)


def parse_feedback_text(text: str, source: str = "feedback.csv") -> Feedback:
    header, rows = _rows(text)
    i_date = _find(header, DATE_HEADERS)
    i_text = _find(header, TEXT_HEADERS)
    i_rating = _find(header, RATING_HEADERS)
    if i_date is None or i_text is None:
        raise InputError(f"{source}: needs a date column and a text/comment column")
    comments: list[Comment] = []
    warnings: list[str] = []
    for lineno, row in enumerate(rows, 2):
        if i_text >= len(row) or not row[i_text].strip():
            continue
        try:
            day = parse_day(row[i_date])
        except (ValueError, IndexError):
            if len(warnings) < 5:
                warnings.append(f"{source}:{lineno}: unreadable date, comment skipped")
            continue
        rating = None
        if i_rating is not None and i_rating < len(row):
            try:
                rating = parse_number(row[i_rating])
            except ValueError:
                rating = None
        comments.append(Comment(day=day, text=" ".join(row[i_text].split())[:1000],
                                rating=rating, line=lineno))
    return Feedback(comments=comments, source=source, warnings=warnings)


def load_feedback(path: str | Path) -> Feedback:
    return parse_feedback_text(_read_text(path), Path(path).name)
