"""Markdown output (for PR comments, wikis, Notion and $GITHUB_STEP_SUMMARY)."""

from __future__ import annotations

from ..badge import badge_markdown
from ..models import Report
from .common import STATUS_WORD, VERDICT_WORD, pts, target_text, value


def _cell(text: object) -> str:
    return str(text).replace("<", "&lt;").replace("|", "\\|").replace("\n", " ")


def render_markdown(report: Report) -> str:
    out = [f"## {_cell(report.title)}", "", _cell(report.context), "",
           badge_markdown(report), "",
           f"**Verdict: {VERDICT_WORD[report.verdict].lower()}** (score {report.score:.2f})", "",
           "| Metric | Result | Baseline | Target | Now | Of the gap |",
           "|---|---|---:|---:|---:|---:|"]
    for r in report.results:
        prog = "–" if r.progress is None else f"{round(r.progress * 100)}%"
        kind = " (guardrail)" if r.target.guardrail else ""
        out.append(f"| {_cell(r.target.name)}{kind} | {STATUS_WORD[r.status]} | "
                   f"{_cell(value(r, r.baseline))} | {_cell(target_text(r))} | "
                   f"{_cell(value(r, r.current))} | {prog} |")
    out += ["", "### What the numbers say", ""]
    out += [f"- {_cell(x)}" for x in report.reasons]
    out += ["", "### What to do next", ""]
    out += [f"{i}. {_cell(x)}" for i, x in enumerate(report.next_steps, 1)]
    s = report.sentiment
    if s.before_n or s.after_n:
        out += ["", "### Feedback", "",
                f"Net sentiment {pts(s.before_net)} before launch ({s.before_n} comments), "
                f"{pts(s.after_net)} after ({s.after_n}). Shift: {pts(s.shift)} points "
                f"({s.verdict})."]
        if s.themes:
            out.append("Rising words: " + ", ".join(f"{_cell(w)} ({b}→{a})"
                                                    for w, b, a in s.themes) + ".")
    if report.llm_note:
        out += ["", "### Commentary", "", f"_{_cell(report.llm_note)}_", "",
                report.llm_commentary.replace("<", "&lt;")]
    if report.warnings:
        out += ["", "<details><summary>Notes on the inputs</summary>", ""]
        out += [f"- {_cell(w)}" for w in report.warnings]
        out += ["", "</details>"]
    out += ["", "_Generated locally by [post-launch-review]"
                "(https://github.com/yashkkapilesh/post-launch-review)._", ""]
    return "\n".join(out)
