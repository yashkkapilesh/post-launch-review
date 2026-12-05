"""shields.io static badge: 'post-launch review | iterate · 1 of 4 targets hit'."""

from __future__ import annotations

from urllib.parse import quote

from .models import Report

COLORS = {"keep": "brightgreen", "iterate": "orange", "kill": "red", "undecided": "lightgrey"}


def message(report: Report) -> str:
    primary = [r for r in report.primary if r.status != "no data"]
    hits = sum(1 for r in primary if r.status == "hit")
    if not primary:
        return f"{report.verdict} · no measurable targets"
    return f"{report.verdict} · {hits} of {len(primary)} targets hit"


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(report: Report) -> str:
    return (f"https://img.shields.io/badge/{_esc('post-launch review')}-{_esc(message(report))}-"
            f"{COLORS.get(report.verdict, 'lightgrey')}")


def badge_markdown(report: Report, link: str = "") -> str:
    img = f"![Post-launch review: {message(report)}]({badge_url(report)})"
    return f"[{img}]({link})" if link else img
