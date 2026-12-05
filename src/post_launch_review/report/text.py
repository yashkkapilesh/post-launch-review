"""Terminal output: one bold finding, aligned target rows, reasons and next steps.

Fits 80 columns. Colour only when asked (``color=True``): the hero in chart blue, statuses in
green / yellow / red, warnings in red.
"""

from __future__ import annotations

import textwrap

from ..models import Report
from .common import STATUS_WORD, VERDICT_WORD, pts, target_text, value

WIDTH = 80
_BLUE = "38;5;32"
_STATUS = {"hit": "32", "held": "32", "partial": "33", "miss": "31", "breached": "31",
           "no data": "2"}
_VERDICT = {"keep": "1;32", "iterate": "1;33", "kill": "1;31", "undecided": "1"}


def _wrap(text: str, width: int = WIDTH, indent: str = "", first: str | None = None
          ) -> list[str]:
    return textwrap.wrap(" ".join(text.split()), width,
                         initial_indent=indent if first is None else first,
                         subsequent_indent=indent, break_long_words=True,
                         break_on_hyphens=False) or [""]


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def render_text(report: Report, color: bool = False) -> str:
    def sgr(code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    srcs = [report.prd.source, report.metrics.source]
    if report.feedback:
        srcs.append(report.feedback.source)
    lines = [f"post-launch-review  {' + '.join(srcs)}", ""]
    title, hero = report.title, report.hero
    if color and hero and hero in title:
        i = title.index(hero)
        head = sgr("1", title[:i]) + sgr("1;" + _BLUE, hero) + sgr("1", title[i + len(hero):])
    else:
        head = sgr("1", title)
    lines.append(head)
    lines.extend(_wrap(report.context))
    lines.append("")
    lines.append(f"  {'Verdict':<12}{sgr(_VERDICT[report.verdict], VERDICT_WORD[report.verdict])}"
                 f"  (score {report.score:.2f}: hit 1, partial 0.5, miss 0)")
    lines.append(f"  {'Launched':<12}{report.launch.isoformat() if report.launch else 'n/a'}"
                 f"   charted {report.as_of.isoformat() if report.as_of else 'n/a'}")
    lines += ["", sgr("1", "Targets"), ""]
    lines.append(f"  {'Metric':<34}{'Result':<10}{'Now':>10}  {'Target':<15}{'Gap':>5}")
    for r in report.results:
        name = r.target.name[:1].upper() + r.target.name[1:]
        if r.target.guardrail:
            name = "Guardrail: " + name[:1].lower() + name[1:]
        word = STATUS_WORD[r.status]
        padded = sgr(_STATUS[r.status], word) + " " * (10 - len(word))
        prog = "" if r.progress is None or r.target.guardrail else f"{round(r.progress * 100)}%"
        lines.append(f"  {_cut(name, 33):<34}{padded}{_cut(value(r, r.current), 10):>10}  "
                     f"{_cut(target_text(r), 14):<15}{prog:>5}")
    lines.append("  Gap: share of the distance from baseline to target covered so far")
    lines += ["", sgr("1", "Why")]
    for x in report.reasons:
        lines.extend(_wrap(x, WIDTH, "    ", "  - "))
    lines += ["", sgr("1", "Next")]
    for i, x in enumerate(report.next_steps, 1):
        lines.extend(_wrap(x, WIDTH, "     ", f"  {i}. "))
    s = report.sentiment
    if s.before_n or s.after_n:
        lines += ["", sgr("1", "Feedback"), ""]
        lines.append(f"  {'Before launch':<16}{s.before_n:>4} comments   net {pts(s.before_net):>4}")
        lines.append(f"  {'After launch':<16}{s.after_n:>4} comments   net {pts(s.after_net):>4}")
        lines.append(f"  {'Shift':<16}{pts(s.shift):>4} points     {s.verdict}")
        if s.themes:
            lines.extend(_wrap("Rising words: " + ", ".join(f"{w} ({b}->{a})"
                                                            for w, b, a in s.themes), WIDTH, "  "))
    for w in report.warnings:
        lines.extend(_wrap((sgr("31", "note: ") if color else "note: ") + w))
    if report.llm_note:
        lines.append("")
        lines.extend(_wrap(report.llm_note))
        if report.llm_commentary:
            lines.append("")
            for para in report.llm_commentary.split("\n"):
                lines.extend(_wrap(para, WIDTH, "  ") if para.strip() else [""])
    return "\n".join(line.rstrip() for line in lines) + "\n"
