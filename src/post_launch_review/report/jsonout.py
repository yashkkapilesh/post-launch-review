"""JSON output: every number the report shows, rounded to 4 decimals."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..models import Comment, Report, Result, Window


def _r(v: float | None) -> float | None:
    return None if v is None else round(v, 4)


def _d(d: object) -> str | None:
    return None if d is None else d.isoformat()  # type: ignore[attr-defined]


def window_dict(w: Window | None) -> dict[str, Any] | None:
    if w is None:
        return None
    return {"start": _d(w.start), "end": _d(w.end), "days": w.n, "mean": _r(w.mean),
            "sd": _r(w.sd)}


def result_dict(r: Result, trace: bool = False) -> dict[str, Any]:
    t = r.target
    out: dict[str, Any] = {
        "metric": t.name, "guardrail": t.guardrail, "direction": t.direction,
        "target": t.target, "unit": t.unit, "prd_baseline": t.baseline,
        "deadline": _d(t.deadline), "prd_line": t.line,
        "column": r.column or None, "match": r.match, "status": r.status,
        "baseline": _r(r.baseline), "current": _r(r.current), "progress": _r(r.progress),
        "evaluated_on": _d(r.evaluated), "deadline_ahead": r.early,
        "pre": window_dict(r.pre), "post": window_dict(r.post),
        "change": _r(r.diff), "ci95": [_r(r.ci[0]), _r(r.ci[1])] if r.ci else None,
        "cohens_d": _r(r.effect), "pre_slope_per_day": _r(r.pre_slope),
        "post_slope_per_day": _r(r.post_slope), "counterfactual": _r(r.counterfactual),
        "lift_over_trend": _r(r.lift), "trend_explains": r.trend_explains,
        "attributable": r.attributable,
    }
    if trace:
        out["trace"] = [[d.isoformat(), _r(v)] for d, v in r.trace]
    return out


def _comment(c: Comment) -> dict[str, Any]:
    return {"date": c.day.isoformat(), "text": c.text, "rating": c.rating,
            "score": _r(c.score), "line": c.line}


def to_dict(r: Report, trace: bool = False) -> dict[str, Any]:
    s = r.sentiment
    return {
        "tool": "post-launch-review", "version": __version__,
        "feature": r.settings.get("name"), "finding": r.title, "hero": r.hero,
        "context": r.context, "verdict": r.verdict, "score": _r(r.score),
        "launch": _d(r.launch), "as_of": _d(r.as_of),
        "inputs": [x for x in (r.prd.source, r.metrics.source,
                               r.feedback.source if r.feedback else None) if x],
        "settings": {k: v for k, v in r.settings.items() if k != "tail"},
        "results": [result_dict(x, trace) for x in r.results],
        "feedback": {
            "verdict": s.verdict, "before": {"comments": s.before_n, "positive": s.before_pos,
                                             "negative": s.before_neg, "net": _r(s.before_net),
                                             "rating": _r(s.before_rating)},
            "after": {"comments": s.after_n, "positive": s.after_pos, "negative": s.after_neg,
                      "net": _r(s.after_net), "rating": _r(s.after_rating)},
            "shift": _r(s.shift),
            "rising_words": [{"word": w, "before": b, "after": a} for w, b, a in s.themes],
            "praise": [_comment(c) for c in s.praise],
            "complaints": [_comment(c) for c in s.complaints],
        },
        "reasons": r.reasons, "next_steps": r.next_steps, "warnings": r.warnings,
        "badge": {"url": badge_url(r), "markdown": badge_markdown(r)},
        "llm": {"note": r.llm_note, "commentary": r.llm_commentary} if r.llm_note else None,
    }


def render_json(r: Report) -> str:
    return json.dumps(to_dict(r, trace=True), indent=2, ensure_ascii=False) + "\n"
