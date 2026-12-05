"""The deterministic post-launch evaluation.

For every PRD target:

1. Match a metrics column: an explicit `column` from the PRD, else the column whose name shares
   the most words with the target (Dice overlap of normalised tokens, at least 0.4).
2. Windows: *pre* is the ``pre_days`` before launch; *post* runs from launch + ``settle_days``
   to the evaluation day (the deadline, or the last data day if the deadline is later).
3. *Current* is the mean of the last ``window`` days up to the evaluation day. The baseline is
   the PRD's own baseline, else the pre-launch mean.
4. Status: **hit** when current meets the target (guardrails: **held**); **partial** when it
   covered at least ``partial`` (default half) of the baseline-to-target gap; otherwise
   **miss** (guardrails: **breached**).
5. Effect: post mean - pre mean with a Welch 95% interval and Cohen's d.
6. Trend check: the pre-launch least-squares trend is projected into the post window. If the
   metric moved the right way but the projection explains at least half of the move, the
   change is flagged as "already under way" and not attributed to the launch.

Recommendation over the primary (non-guardrail) targets, scoring hit 1, partial 0.5, miss 0:
**keep** at 0.75 or more with no guardrail breached and feedback not worse; **kill** at 0.25 or
less when no target moved beyond its pre-launch trend and feedback did not improve;
**iterate** otherwise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import sentiment as senti
from . import stats
from .models import Comment, Feedback, Metrics, Prd, Report, Result, Sentiment, Target, Window
from .redact import redact

TOKEN_STOP = frozenset(["the", "of", "a", "an", "per", "in", "on", "by", "for", "to", "and", "or", "with", "from", "at", "as", "is", "are", "rate", "number", "count", "total", "avg", "average", "mean", "daily"])
SYNONYMS = {
    "wau": ["weekly", "active", "user"], "dau": ["daily", "active", "user"],
    "mau": ["monthly", "active", "user"], "secs": ["second"], "sec": ["second"],
    "s": ["second"], "ms": ["millisecond"], "duration": ["time"], "latency": ["time"],
    "pct": ["percent"], "share": ["percent"], "conv": ["conversion"], "cvr": ["conversion"],
    "repeat": ["repeat"], "order": ["order"], "purchase": ["order"], "tickets": ["ticket"],
    "csat": ["satisfaction"], "nps": ["promoter"], "1k": ["thousand"], "k": ["thousand"],
    "adoption": ["adoption", "usage"], "usage": ["adoption", "usage"],
}
GOOD = {"up": 1, "min": 1, "down": -1, "max": -1}


@dataclass
class Options:
    launch: date | None = None
    as_of: date | None = None
    pre_days: int = 28
    settle_days: int = 7
    window: int = 14
    partial: float = 0.5
    min_feedback: int = 5
    name: str = ""
    redact: bool = False
    redact_names: list[str] = field(default_factory=list)
    quotes: bool = True


class EngineError(ValueError):
    pass


# --------------------------------------------------------------------------- matching


def tokens(text: str) -> set[str]:
    out: set[str] = set()
    for w in re.split(r"[^a-z0-9]+", text.lower()):
        if not w or w in TOKEN_STOP or w.isdigit():
            continue
        w = w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
        out.update(SYNONYMS.get(w, [w]))
    return out


def dice(a: set[str], b: set[str]) -> float:
    return 0.0 if not a or not b else 2 * len(a & b) / (len(a) + len(b))


def match_columns(targets: list[Target], columns: list[str]) -> list[tuple[str, str]]:
    """(column, how) for each target: explicit, name or none. Greedy by score, so two targets
    only share a column when nothing else fits."""
    norm = {re.sub(r"[^a-z0-9]+", "_", c.lower()).strip("_"): c for c in columns}
    out: list[tuple[str, str] | None] = [None] * len(targets)
    for i, t in enumerate(targets):
        if t.column:
            key = re.sub(r"[^a-z0-9]+", "_", t.column.lower()).strip("_")
            if key in norm:
                out[i] = (norm[key], "explicit")
    pairs = []
    for i, t in enumerate(targets):
        if out[i] is not None:
            continue
        tt = tokens(t.name)
        for c in columns:
            s = dice(tt, tokens(c))
            if s >= 0.4:
                pairs.append((-s, i, c))
    used = {o[0] for o in out if o}
    for _neg, i, c in sorted(pairs):
        if out[i] is None and c not in used:
            out[i] = (c, "name")
            used.add(c)
    for _neg, i, c in sorted(pairs):
        if out[i] is None:
            out[i] = (c, "name")
    return [o or ("", "none") for o in out]


# --------------------------------------------------------------------------- one target


def _window(series: dict[date, float], start: date, end: date) -> tuple[Window, list[date],
                                                                         list[float]]:
    days = [d for d in series if start <= d <= end]
    vals = [series[d] for d in days]
    return (Window(start=days[0] if days else None, end=days[-1] if days else None,
                   n=len(vals), mean=stats.mean(vals), sd=stats.sd(vals)), days, vals)


def _scaled(series: dict[date, float], t: Target) -> dict[date, float]:
    """A target written as 22% against a column holding 0.22: read the column in percent."""
    if t.unit == "%" and series and max(abs(v) for v in series.values()) <= 1.0 \
            and abs(t.target) > 1:
        return {d: v * 100 for d, v in series.items()}
    return series


def evaluate(t: Target, column: str, how: str, series: dict[date, float] | None,
             launch: date, as_of: date, opts: Options) -> Result:
    r = Result(target=t, column=column, match=how, status="no data")
    if not series:
        r.note = "no metrics column matched this target"
        return r
    s = _scaled(series, t)
    end = min(t.deadline, as_of) if t.deadline else as_of
    r.early = bool(t.deadline and t.deadline > as_of)
    r.evaluated = end
    pre, pre_days, pre_vals = _window(s, launch - timedelta(days=opts.pre_days),
                                      launch - timedelta(days=1))
    post, post_days, post_vals = _window(s, launch + timedelta(days=opts.settle_days), end)
    cur = [v for d, v in s.items() if end - timedelta(days=opts.window) < d <= end
           and d >= launch]
    r.pre, r.post = pre, post
    r.trace = [(d, v) for d, v in s.items() if launch - timedelta(days=opts.pre_days) <= d <= end]
    if not cur:
        r.note = "no data after launch"
        return r
    r.current = sum(cur) / len(cur)
    r.baseline = t.baseline if t.baseline is not None else pre.mean
    sign = GOOD[t.direction]
    met = (r.current - t.target) * sign >= 0
    if r.baseline is not None and t.target != r.baseline:
        r.progress = (r.current - r.baseline) / (t.target - r.baseline)
    if t.direction in ("max", "min"):
        r.status = "held" if met else "breached"
    elif met:
        r.status = "hit"
    elif r.progress is not None and r.progress >= opts.partial:
        r.status = "partial"
    else:
        r.status = "miss"

    if pre.n >= 2 and post.n >= 2:
        r.diff = post.mean - pre.mean  # type: ignore[operator]
        r.ci = stats.welch_ci(pre_vals, post_vals)
        r.effect = stats.cohens_d(pre_vals, post_vals)
        xs_pre = [d.toordinal() for d in pre_days]
        xs_post = [d.toordinal() for d in post_days]
        r.pre_slope = stats.slope(xs_pre, pre_vals) if pre.n >= 14 else None
        r.post_slope = stats.slope(xs_post, post_vals)
        proj = 0.0
        if r.pre_slope is not None:
            proj = r.pre_slope * (sum(xs_post) / len(xs_post) - sum(xs_pre) / len(xs_pre))
        r.counterfactual = pre.mean + proj  # type: ignore[operator]
        r.lift = post.mean - r.counterfactual  # type: ignore[operator]
        moved = r.diff * sign > 0 and (r.ci is None or min(r.ci[0] * sign, r.ci[1] * sign) > 0)
        r.trend_explains = bool(moved and r.lift * sign <= 0.5 * r.diff * sign)
        r.attributable = bool(moved and not r.trend_explains)
    return r


# --------------------------------------------------------------------------- feedback


def analyze_feedback(fb: Feedback | None, launch: date, as_of: date, opts: Options,
                     feature: str = "") -> Sentiment:
    s = Sentiment()
    if fb is None or not fb.comments:
        return s
    for c in fb.comments:
        c.score = senti.score(c.text)
    usable = [c for c in fb.comments if c.day <= as_of]
    before = [c for c in usable if c.day < launch]
    after = [c for c in usable if c.day >= launch]
    s.before_n, s.after_n = len(before), len(after)
    s.before_net, s.after_net = senti.net(before), senti.net(after)
    s.before_pos = sum(1 for c in before if c.score > 0)
    s.before_neg = sum(1 for c in before if c.score < 0)
    s.after_pos = sum(1 for c in after if c.score > 0)
    s.after_neg = sum(1 for c in after if c.score < 0)
    rb = [c.rating for c in before if c.rating is not None]
    ra = [c.rating for c in after if c.rating is not None]
    s.before_rating, s.after_rating = stats.mean(rb), stats.mean(ra)
    if s.before_net is not None and s.after_net is not None:
        s.shift = s.after_net - s.before_net
    if len(before) < opts.min_feedback or len(after) < opts.min_feedback:
        s.verdict = "too few"
    elif s.shift is not None and s.shift >= 0.10:
        s.verdict = "better"
    elif s.shift is not None and s.shift <= -0.10:
        s.verdict = "worse"
    else:
        s.verdict = "flat"
    s.themes = senti.themes(before, after, exclude=senti.tokens(feature))
    if opts.quotes:
        def pick(cs: list[Comment]) -> list[Comment]:
            out = []
            for c in cs[:2]:
                text = redact(c.text, opts.redact_names) if opts.redact else c.text
                out.append(Comment(day=c.day, text=text, rating=c.rating, score=c.score,
                                   line=c.line))
            return out

        pos = sorted((c for c in after if c.score > 0), key=lambda c: (-c.score, c.day, c.line))
        neg = sorted((c for c in after if c.score < 0), key=lambda c: (c.score, c.day, c.line))
        s.praise, s.complaints = pick(pos), pick(neg)
    return s


# --------------------------------------------------------------------------- wording


def fmt(v: float | None, unit: str = "") -> str:
    """Human number with the target's unit: 22%, 58 s, 1.62, 12,400."""
    if v is None:
        return "n/a"
    a = abs(v)
    if a >= 1000:
        s = f"{v:,.0f}"
    elif a >= 100:
        s = f"{v:.0f}"
    elif a >= 10:
        s = f"{v:.1f}".rstrip("0").rstrip(".")
    else:
        s = f"{v:.2f}".rstrip("0").rstrip(".")
    if s in ("-0", ""):
        s = "0"
    if not unit:
        return s
    return f"{s}{unit}" if unit in ("%", "×") else f"{s} {unit}"


def _names(rs: list[Result]) -> str:
    names = [low(r.target.name) for r in rs]
    if len(names) <= 2:
        return " and ".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def low(s: str) -> str:
    """Lower-case the first letter for use mid-sentence, unless it starts an acronym."""
    return s if s[:2].isupper() else s[:1].lower() + s[1:]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def reasons_for(report_results: list[Result], sent: Sentiment, as_of: date) -> list[str]:
    out: list[str] = []
    for r in report_results:
        t = r.target
        cur, tgt = fmt(r.current, t.unit), fmt(t.target, t.unit)
        if r.status == "hit":
            line = f"{_cap(t.name)} reached {cur} against a target of {tgt}."
        elif r.status == "partial":
            line = (f"{_cap(t.name)} covered {round((r.progress or 0) * 100)}% of the way to "
                    f"{tgt} ({fmt(r.baseline, t.unit)} to {cur}).")
        elif r.status == "miss":
            if r.progress is not None and r.progress < 0:
                line = f"{_cap(t.name)} moved the wrong way: {fmt(r.baseline, t.unit)} to {cur}."
            else:
                line = f"{_cap(t.name)} is at {cur}, short of {tgt}."
        elif r.status == "breached":
            line = f"Guardrail breached: {low(t.name)} at {cur} against a limit of {tgt}."
        elif r.status == "held":
            line = f"Guardrail held: {low(t.name)} at {cur} (limit {tgt})."
        else:
            line = f"{_cap(t.name)}: no matching column in the metrics file."
        if r.trend_explains:
            line += " It was already moving before launch; the old trend explains most of it."
        if r.early and t.deadline:
            line += f" Deadline {t.deadline.isoformat()} is still ahead; judged on data to " \
                    f"{as_of.isoformat()}."
        out.append(line)
    if sent.verdict in ("better", "worse", "flat") and sent.shift is not None:
        word = {"better": "warmer", "worse": "colder", "flat": "about the same"}[sent.verdict]
        out.append(f"Feedback is {word} after launch: net sentiment {_pts(sent.before_net)} "
                   f"before, {_pts(sent.after_net)} after ({sent.before_n} and {sent.after_n} "
                   "comments).")
    return out


def _pts(v: float | None) -> str:
    if v is None:
        return "n/a"
    p = round(v * 100)
    return f"+{p}" if p > 0 else str(p)


def decide(primary: list[Result], guards: list[Result], sent: Sentiment
           ) -> tuple[str, float]:
    judged = [r for r in primary if r.status in ("hit", "partial", "miss")]
    if not judged:
        return "undecided", 0.0
    score = sum({"hit": 1.0, "partial": 0.5}.get(r.status, 0.0) for r in judged) / len(judged)
    breached = any(r.status == "breached" for r in guards)
    if score >= 0.75 and not breached and sent.verdict != "worse":
        return "keep", score
    if score <= 0.25 and not any(r.attributable for r in judged) and sent.verdict != "better":
        return "kill", score
    return "iterate", score


def next_steps(verdict: str, feature: str, results: list[Result], sent: Sentiment,
               as_of: date) -> list[str]:
    steps: list[str] = []
    review = (as_of + timedelta(days=30)).isoformat()
    open_ = [r for r in results if r.status in ("partial", "miss") and not r.target.guardrail]
    breached = [r for r in results if r.status == "breached"]
    if verdict == "keep":
        steps.append(f"Keep {feature}. Move it to normal ownership and stop treating it as a "
                     "launch.")
        held = [r for r in results if r.status == "held"]
        if held:
            steps.append(f"Keep a monthly eye on {_names(held)}; it held, keep it that way.")
        steps.append("Write down which bet paid off, so the next PRD can reuse the reasoning.")
    elif verdict == "kill":
        steps.append(f"Plan the removal of {feature}: who uses it today, what replaces it, and "
                     "the date it goes.")
        steps.append("Keep the data and this review; a dead feature is still a cheap lesson.")
    elif verdict == "undecided":
        steps.append("Map each PRD target to a metrics column (name it in backticks in the PRD) "
                     "and run the review again.")
    else:
        for r in open_[:3]:
            gap = abs(r.target.target - (r.current or 0))
            left = f"{gap:.1f} points" if r.target.unit == "%" else fmt(gap, r.target.unit)
            steps.append(f"Close the gap on {low(r.target.name)}: {fmt(r.current, r.target.unit)}"
                         f" now, {fmt(r.target.target, r.target.unit)} needed ({left} to go).")
        steps.append(f"Run this review again on {review} with the same files and settings.")
    for r in breached:
        steps.insert(0, f"Fix the guardrail first: {low(r.target.name)} is over its limit of "
                        f"{fmt(r.target.target, r.target.unit)}.")
    trend = [r for r in results if r.trend_explains]
    if trend:
        steps.append(f"Do not credit the launch for {_names(trend)}: it was already moving. "
                     "A holdout group would settle it.")
    sour = [w for w, _b, _a in sent.themes
            if any(w in senti.tokens(c.text) for c in sent.complaints)]
    if sour:
        steps.append(f"Read the comments that mention “{sour[0]}”: the word rose most after "
                     "launch, and it comes up in complaints.")
    return steps


def headline(feature: str, verdict: str, results: list[Result]) -> tuple[str, str, str]:
    """(title, hero, tail). The hero appears inside the title."""
    primary = [r for r in results if not r.target.guardrail and r.status != "no data"]
    hits = sum(1 for r in primary if r.status == "hit")
    hero = f"{hits} of {len(primary)}"
    word = {"keep": "Keep it.", "iterate": "Iterate.", "kill": "Kill it.",
            "undecided": "Not enough data to call."}[verdict]
    if not primary:
        return f"{feature} has no measurable targets yet", "0 of 0", "targets measurable yet."
    noun = "target" if len(primary) == 1 else "targets"
    title = f"{feature} hit {hero} {noun}. {word}"
    partial = sum(1 for r in primary if r.status == "partial")
    tail = f"{noun} hit" + (f", {partial} partway" if partial else "") + f". {word}"
    return title, hero, tail


def context_line(launch: date, results: list[Result], sent: Sentiment, opts: Options) -> str:
    post_days = max((r.post.n for r in results if r.post), default=0)
    bits = [f"Launched {launch.isoformat()}; judged on {post_days} days of data after launch against "
            f"{opts.pre_days} days before."]
    hit = [r for r in results if r.status == "hit"]
    part = [r for r in results if r.status == "partial"]
    miss = [r for r in results if r.status == "miss"]
    if hit:
        bits.append(f"{_cap(_names(hit))} hit {'its target' if len(hit) == 1 else 'their targets'}.")
    if part:
        bits.append(f"{_cap(_names(part))} moved partway.")
    if miss:
        bits.append(f"{_cap(_names(miss))} missed.")
    if any(r.status == "breached" for r in results):
        bits.append("A guardrail was breached.")
    if sent.verdict in ("better", "worse"):
        bits.append(f"Feedback got {'warmer' if sent.verdict == 'better' else 'colder'} "
                    f"({_pts(sent.shift)} points net).")
    return " ".join(bits)


# --------------------------------------------------------------------------- entry point


def analyze(prd: Prd, metrics: Metrics, feedback: Feedback | None = None,
            opts: Options | None = None) -> Report:
    opts = opts or Options()
    launch = opts.launch or prd.launch
    if launch is None:
        raise EngineError("no launch date: add 'Launch date: YYYY-MM-DD' to the PRD or pass "
                          "--launch")
    last = metrics.last
    as_of = opts.as_of or last or launch
    if last and as_of > last:
        as_of = last
    if as_of < launch:
        raise EngineError(f"no data after the launch date {launch.isoformat()}")
    matches = match_columns(prd.targets, list(metrics.series))
    results = [evaluate(t, col, how, metrics.series.get(col), launch, as_of, opts)
               for t, (col, how) in zip(prd.targets, matches)]
    feature = " ".join(opts.name.split())[:60] or prd.title
    sent = analyze_feedback(feedback, launch, as_of, opts, feature)
    primary = [r for r in results if not r.target.guardrail]
    guards = [r for r in results if r.target.guardrail]
    verdict, score = decide(primary, guards, sent)
    title, hero, tail = headline(feature, verdict, results)
    warnings = [*prd.warnings, *metrics.warnings, *(feedback.warnings if feedback else [])]
    for r in results:
        if r.status == "no data":
            warnings.append(f"{prd.source}:{r.target.line}: no metrics column matched "
                            f"“{r.target.name}”; name it in backticks")
    report = Report(
        prd=prd, metrics=metrics, feedback=feedback, results=results, sentiment=sent,
        launch=launch, as_of=as_of, verdict=verdict, score=score,
        reasons=reasons_for(results, sent, as_of),
        next_steps=next_steps(verdict, feature, results, sent, as_of),
        title=title, hero=hero, context=context_line(launch, results, sent, opts),
        settings={"pre_days": opts.pre_days, "settle_days": opts.settle_days,
                  "window": opts.window, "partial": opts.partial, "name": feature,
                  "redact": opts.redact},
        warnings=warnings)
    report.settings["tail"] = tail
    return report
