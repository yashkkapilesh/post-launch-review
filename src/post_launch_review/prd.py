"""Extract the feature name, launch date and numeric success targets from a Markdown PRD.

Deterministic rules, no model. A target is a bullet, numbered item or table row with a
number in it, inside a section whose heading mentions success, metrics, goals, targets, KPIs,
OKRs or guardrails (if the PRD has no such section, every line with a direction word is
considered). Supported phrasings, all case-insensitive:

    - Increase 30-day repeat purchase rate from 18% to 22% by 2026-11-15
    - Reduce median checkout time from 94 s to under 60 s by Nov 15, 2026
    - Reorder adoption: 25% of weekly active users by Q4 2026
    - Guardrail: support tickets per 1k orders stay below 6
    - Orders per weekly active user 1.4 -> 1.7 within 60 days of launch
    | Metric | Baseline | Target | By |   (a Markdown table; a "Type" column may say guardrail)

A metrics column can be named explicitly in backticks: "Increase `repeat_rate_30d` ...".
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

from .dates import DATE_RE, parse_date
from .models import Prd, Target

MAX_BYTES = 2 * 1024 * 1024

SECTION_RE = re.compile(
    r"success|metric|goal|target|kpi|okr|guardrail|measur|outcome|objective", re.I)
GUARD_RE = re.compile(r"guardrail|must not|must stay|do not regress|counter[- ]?metric", re.I)
LABEL_RE = re.compile(
    r"^(?:(?:primary|secondary|north[- ]star|success|leading|lagging)\s+)?"
    r"(?:guardrail|goal|target|kpi|metric|okr|key result|kr|objective|north[- ]star|primary"
    r"|secondary|outcome)s?\s*\d*\s*[:.\-–—]\s*", re.I)
LAUNCH_RE = re.compile(
    r"(?:launch(?:ed|es|ing)?|release[sd]?|ship(?:ped|s|ping)?|go[- ]live|ga)"
    r"(?:\s+(?:date|day|on|at|planned))*\s*[:=\-–—]?\s*\**\s*", re.I)
UP_WORDS = r"increase|raise|grow|improve|lift|boost|double|triple|expand|accelerate|reach|hit"
DOWN_WORDS = r"reduce|decrease|cut|lower|drop|shrink|halve|shorten|minimi[sz]e|bring down"
LESS = r"below|under|less than|fewer than|at most|no more than|max(?:imum)?(?: of)?|<=|≤|<"
MORE = r"above|over|more than|at least|no less than|min(?:imum)?(?: of)?|>=|≥|>"
NUM = r"(?<![\w.])[-−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])[-−]?\d+(?:\.\d+)?"
UNIT = (r"(?:\s*(?P<unit>%|pp|percent|ms|milliseconds|seconds|secs|sec|s|minutes|mins|min|"
        r"hours|hrs|h|days|d|k|m|x)(?![A-Za-z0-9_-]))?")
NUM_RE = re.compile(rf"(?P<num>{NUM})(?:(?P<mult>[kKmM])\b)?{UNIT}")
DOWNISH = re.compile(r"time|latency|churn|error|ticket|cost|bounce|abandon|crash|refund|"
                     r"complain|p\d\d|wait|delay|drop[- ]?off|fail|incident|cancel", re.I)
UNIT_NAMES = {"percent": "%", "pp": "%", "milliseconds": "ms", "seconds": "s", "secs": "s",
              "sec": "s", "minutes": "min", "mins": "min", "hours": "h", "hrs": "h",
              "days": "d", "x": "×"}


def _clean(line: str) -> str:
    s = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?", "", line)
    s = s.replace("**", "").replace("__", "")
    s = s.replace("→", " -> ").replace("−", "-")
    return " ".join(s.split())


def _number(m: re.Match[str]) -> tuple[float, str]:
    value = float(m.group("num").replace(",", "").replace("−", "-"))
    mult = (m.group("mult") or "").lower()
    unit = (m.group("unit") or "").lower()
    if mult == "k" or unit == "k":
        value *= 1000
        unit = "" if unit == "k" else unit
    elif mult == "m" or unit == "m":
        value *= 1_000_000
        unit = "" if unit == "m" else unit
    return value, UNIT_NAMES.get(unit, unit)


def _deadline(text: str, launch: date | None) -> tuple[date | None, str, bool]:
    """Find "by <date>" / "within N days of launch"; return (deadline, text without it,
    relative-to-launch flag)."""
    m = re.search(r"\b(?:within|in)\s+(\d{1,3})\s+(day|week)s?\s+(?:of|after|post|from)\s+"
                  r"(?:the\s+)?launch\b|\b(\d{1,3})\s+(day|week)s?\s+(?:after|post)[- ]launch\b",
                  text, re.I)
    if m:
        n = int(m.group(1) or m.group(3))
        unit = (m.group(2) or m.group(4)).lower()
        days = n * (7 if unit == "week" else 1)
        rest = (text[: m.start()] + text[m.end():]).strip()
        return (launch + timedelta(days=days) if launch else None), rest, True
    m = re.search(rf"\b(?:by|before|until|no later than|deadline:?)\s+(?:the\s+)?(?:{DATE_RE.pattern})",
                  text, re.I)
    if m:
        d = parse_date(m.group(0).split(None, 1)[1])
        return d, (text[: m.start()] + text[m.end():]).strip(), False
    return None, text, False


def _strip_name(name: str) -> str:
    name = re.sub(rf"^(?:{UP_WORDS}|{DOWN_WORDS}|keep|maintain|hold|ensure|get)\b\s*(?:the\s+)?",
                  "", name.strip(" :-–—,"), flags=re.I)
    name = re.sub(r"\b(?:should|must|will|to|is|are|stays?|remains?|goes|go|of|at|by|be|"
                  r"from|the|=|:)\s*$", "", name.strip(" :-–—,"), flags=re.I)
    name = re.sub(r"\b(?:should|must|will|stays?|remains?)\s*$", "", name.strip(" :-–—,"),
                  flags=re.I)
    return name.strip(" :-–—,()")


def parse_target(line: str, launch: date | None = None, guardrail: bool = False,
                 lineno: int = 0) -> Target | None:
    """Parse one PRD line into a :class:`Target`, or None if it holds no numeric target."""
    raw = _clean(line)
    if not raw or raw.startswith(("#", "|", ">")):
        return None
    m = LABEL_RE.match(raw)
    if m and re.search(r"guardrail", m.group(0), re.I):
        guardrail = True
    guardrail = guardrail or bool(GUARD_RE.search(raw))
    body = raw[m.end():] if m else raw
    column = ""
    cm = re.search(r"`([A-Za-z0-9_.\-]{1,64})`", body)
    if cm:
        column = cm.group(1)
    deadline, body, _ = _deadline(body, launch)
    body = DATE_RE.sub(" ", body)
    scan = re.sub(r"`[^`]*`", lambda x: " " * len(x.group(0)), body)
    scan = re.sub(r"\(([^)]*)\)", lambda x: " " * len(x.group(0)), scan)

    direction = ""
    baseline: float | None = None
    target: float | None = None
    unit = ""
    name_end = 0
    pat_from = re.compile(rf"\bfrom\s+(?:about\s+|~)?(?P<a>{NUM_RE.pattern})\s*(?:to|->|-)\s*"
                          rf"(?:(?P<cmp>{LESS}|{MORE})\s*)?(?P<b>{NUM_RE.pattern.replace('?P<', '?P<b_')})",
                          re.I)
    pat_arrow = re.compile(rf"(?P<a>{NUM_RE.pattern})\s*->\s*(?:(?P<cmp>{LESS}|{MORE})\s*)?"
                           rf"(?P<b>{NUM_RE.pattern.replace('?P<', '?P<b_')})", re.I)
    for pat in (pat_from, pat_arrow):
        fm = pat.search(scan)
        if fm:
            a = NUM_RE.match(fm.group("a"))
            b = NUM_RE.match(fm.group("b"))
            if a and b:
                baseline, ua = _number(a)
                target, ub = _number(b)
                unit = ub or ua
                if ua and not ub:  # "18% to 22" keeps the unit
                    unit = ua
                name_end = fm.start()
                cmp_word = (fm.group("cmp") or "").lower()
                if guardrail and cmp_word:
                    direction = "max" if re.fullmatch(LESS, cmp_word) else "min"
                else:
                    direction = "up" if target >= baseline else "down"
                break
    if target is None:
        km = re.search(rf"(?P<kw>{LESS}|{MORE}|\bto\b|:|=|\bof\b|\bat\b|\breach(?:es)?\b|"
                       rf"\bhits?\b|\btarget(?:ing)?\b)\s*(?:about\s+|~)?(?=[-\d])", scan, re.I)
        nm = NUM_RE.search(scan, km.end()) if km else None
        if nm is None:
            return None
        target, unit = _number(nm)
        name_end = km.start() if km else nm.start()  # type: ignore[union-attr]
        kw = km.group("kw").lower() if km else ""
        lead = scan[:name_end]
        if re.fullmatch(LESS, kw):
            direction = "max" if guardrail or re.search(r"\b(?:stay|keep|remain|hold)", scan,
                                                        re.I) else "down"
            guardrail = guardrail or direction == "max"
        elif re.fullmatch(MORE, kw):
            direction = "min" if guardrail or re.search(r"\b(?:stay|keep|remain|hold)", scan,
                                                        re.I) else "up"
            guardrail = guardrail or direction == "min"
        elif re.search(rf"\b(?:{DOWN_WORDS})\b", lead, re.I):
            direction = "down"
        elif re.search(rf"\b(?:{UP_WORDS})\b", lead, re.I):
            direction = "up"
        else:
            direction = "down" if DOWNISH.search(lead) else "up"
            if guardrail:
                direction = "max" if direction == "down" else "min"
    if guardrail and direction in ("up", "down") and baseline is None:
        direction = "min" if direction == "up" else "max"
    name = _strip_name(" ".join(scan[:name_end].replace("`", " ").split()))
    if not name and column:
        name = column
    if not name or len(name) < 2:
        return None
    return Target(name=name[:120], direction=direction, target=target, baseline=baseline,
                  unit=unit, deadline=deadline, column=column, guardrail=guardrail,
                  line=lineno, text=raw[:300])


def _table_targets(rows: list[tuple[int, list[str]]], launch: date | None,
                   guard_section: bool) -> list[Target]:
    header = [c.strip().lower() for c in rows[0][1]]

    def col(*words: str) -> int | None:
        for i, h in enumerate(header):
            if any(w in h for w in words):
                return i
        return None

    i_metric = col("metric", "kpi", "measure", "goal", "name")
    i_base = col("baseline", "current", "today", "from", "before")
    i_target = col("target", "goal value", "to", "success", "threshold")
    if i_target == i_metric:
        i_target = None
    i_by = col("by", "deadline", "date", "when")
    i_type = col("type", "kind", "role")
    i_col = col("column", "source", "field", "event")
    if i_metric is None or i_target is None:
        return []
    out = []
    for lineno, cells in rows[1:]:
        if len(cells) < len(header) or all(set(c.strip()) <= set("-: ") for c in cells):
            continue

        def cell(i: int | None, cells: list[str] = cells) -> str:
            return cells[i].strip() if i is not None and i < len(cells) else ""

        name = cell(i_metric).replace("**", "")
        guard = guard_section or "guardrail" in cell(i_type).lower()
        column = cell(i_col).strip("` ") if i_col is not None else ""
        cm = re.search(r"`([A-Za-z0-9_.\-]{1,64})`", name)
        if cm:
            column = column or cm.group(1)
            name = name.replace(cm.group(0), "").strip(" ()") or cm.group(1)
        tcell = cell(i_target)
        tm = NUM_RE.search(tcell)
        if not tm or not name:
            continue
        target, unit = _number(tm)
        baseline = None
        bm = NUM_RE.search(cell(i_base)) if i_base is not None else None
        if bm:
            baseline, bunit = _number(bm)
            unit = unit or bunit
        if re.search(rf"^\s*(?:{LESS})", tcell, re.I):
            direction = "max" if guard or baseline is None else "down"
        elif re.search(rf"^\s*(?:{MORE})", tcell, re.I):
            direction = "min" if guard or baseline is None else "up"
        elif baseline is not None:
            direction = "up" if target >= baseline else "down"
        else:
            direction = "down" if DOWNISH.search(name) else "up"
        if guard and direction in ("up", "down"):
            direction = "min" if direction == "up" else "max"
        if direction in ("max", "min") and not guard and baseline is None:
            guard = True
        deadline, _, _ = _deadline(f"by {cell(i_by)}", launch) if cell(i_by) else (None, "", 0)
        if deadline is None and cell(i_by):
            deadline, _, _ = _deadline(cell(i_by), launch)
        out.append(Target(name=name[:120], direction=direction, target=target,
                          baseline=baseline, unit=unit, deadline=deadline, column=column,
                          guardrail=guard, line=lineno, text=" | ".join(cells)[:300]))
    return out


def _front_matter(lines: list[str]) -> tuple[dict[str, str], int]:
    if not lines or lines[0].strip() != "---":
        return {}, 0
    meta: dict[str, str] = {}
    for i, line in enumerate(lines[1:60], 1):
        if line.strip() in ("---", "..."):
            return meta, i + 1
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip("\"'")
    return {}, 0


def find_launch(lines: list[str], meta: dict[str, str]) -> date | None:
    for key in ("launch", "launch_date", "launched", "release", "release_date", "ship_date",
                "go_live"):
        if meta.get(key):
            d = parse_date(meta[key])
            if d:
                return d
    for line in lines:
        s = line.replace("**", "").replace("__", "")
        for m in LAUNCH_RE.finditer(s):
            dm = DATE_RE.match(s, m.end())
            if dm:
                d = parse_date(dm.group(0))
                if d:
                    return d
    return None


def _title(lines: list[str], meta: dict[str, str]) -> str:
    title = meta.get("title", "")
    if not title:
        for line in lines:
            if line.startswith("# "):
                title = line[2:].strip()
                break
    title = re.sub(r"^(?:prd|product requirements?(?: document)?|spec|one[- ]pager)\s*[:\-–—]\s*",
                   "", title, flags=re.I)
    title = re.sub(r"\s*[:\-–—]\s*(?:prd|product requirements?(?: document)?|spec)$", "",
                   title, flags=re.I)
    return " ".join(title.replace("*", "").replace("`", "").split())[:80] or "The launch"


def parse_prd_text(text: str, source: str = "prd.md", launch: date | None = None) -> Prd:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    meta, body_start = _front_matter(lines)
    found_launch = find_launch(lines, meta)
    launch = launch or found_launch
    warnings: list[str] = []

    sections: list[tuple[str, int, int]] = []  # heading, start, end (exclusive)
    current = ("", body_start)
    for i in range(body_start, len(lines)):
        if re.match(r"^#{1,6}\s", lines[i]):
            sections.append((current[0], current[1], i))
            current = (lines[i].lstrip("#").strip(), i + 1)
    sections.append((current[0], current[1], len(lines)))
    metric_sections = [s for s in sections if s[0] and SECTION_RE.search(s[0])]
    strict = not metric_sections
    scope = metric_sections or [("", body_start, len(lines))]

    targets: list[Target] = []
    for heading, start, end in scope:
        guard = bool(re.search(r"guardrail|counter", heading, re.I))
        table: list[tuple[int, list[str]]] = []
        for i in range(start, end + 1):
            line = lines[i] if i < end else ""
            if line.strip().startswith("|"):
                table.append((i + 1, [c for c in line.strip().strip("|").split("|")]))
                continue
            if table:
                targets.extend(_table_targets(table, launch, guard))
                table = []
            if i >= end or not re.search(r"\d", line):
                continue
            if strict and not re.search(rf"\b(?:{UP_WORDS}|{DOWN_WORDS})\b|{LESS}|{MORE}",
                                        line, re.I):
                continue
            t = parse_target(line, launch, guard, i + 1)
            if t:
                targets.append(t)
    seen: set[tuple[str, float]] = set()
    unique = []
    for t in targets:
        key = (t.name.lower(), t.target)
        if key not in seen:
            seen.add(key)
            unique.append(t)
    if not unique:
        warnings.append("no numeric targets found; write them as e.g. "
                        "'Increase activation from 32% to 40% by 2026-11-30'")
    if launch is None:
        warnings.append("no launch date found; add 'Launch date: YYYY-MM-DD' or pass --launch")
    return Prd(title=_title(lines, meta), launch=launch, targets=unique[:40], source=source,
               warnings=warnings)


def parse_prd(path: str | Path, launch: date | None = None) -> Prd:
    p = Path(path)
    if not p.is_file():
        raise OSError(f"{path}: no such file")
    if p.stat().st_size > MAX_BYTES:
        raise OSError(f"{path}: larger than {MAX_BYTES // (1024 * 1024)} MiB")
    text = p.read_bytes().decode("utf-8-sig", errors="replace")
    return parse_prd_text(text, p.name, launch)
