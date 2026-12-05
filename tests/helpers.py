"""Small builders shared by the tests."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from post_launch_review.engine import Options, analyze
from post_launch_review.load import load_feedback, load_metrics, parse_metrics_text
from post_launch_review.models import Report
from post_launch_review.prd import parse_prd, parse_prd_text

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
LAUNCH = date(2026, 9, 15)


def example_report(**opts: object) -> Report:
    return analyze(parse_prd(EXAMPLES / "prd.md"), load_metrics(EXAMPLES / "metrics.csv"),
                   load_feedback(EXAMPLES / "feedback.csv"), Options(**opts))  # type: ignore[arg-type]


def series_csv(column: str, before: float, after: float, slope: float = 0.0,
               days_before: int = 30, days_after: int = 40) -> str:
    rows = [f"date,{column}"]
    for i in range(-days_before, days_after):
        d = LAUNCH + timedelta(days=i)
        v = (before if i < 0 else after) + slope * i + (0.01 if i % 2 else -0.01)
        rows.append(f"{d.isoformat()},{v:.4f}")
    return "\n".join(rows) + "\n"


def quick(prd_body: str, csv_text: str, **opts: object) -> Report:
    prd = parse_prd_text(f"# Feature X\n\nLaunch date: 2026-09-15\n\n## Success metrics\n\n"
                         f"{prd_body}\n")
    return analyze(prd, parse_metrics_text(csv_text), None, Options(**opts))  # type: ignore[arg-type]
