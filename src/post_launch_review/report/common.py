"""Shared design tokens, fonts, text fitting and number formatting for every renderer."""

from __future__ import annotations

import base64
from functools import lru_cache
from importlib import resources

from ..engine import fmt
from ..models import Report, Result

TOOL = "post-launch-review"
REPO = "github.com/yashkkapilesh/post-launch-review"

# Signature: a patient chart on a clipboard, lying on a chart-blue field.
BLUE = "#0369A1"  # the field
BLUE_DEEP = "#075985"  # the clipboard board
FIELD_INK = "#FFFFFF"
FIELD_INK_2 = "#D6E8F5"  # secondary text on the field (AA on BLUE)
FIELD_RULE = "#4A93C2"
SHEET = "#FFFFFF"
GRID_MINOR = "#E8F1F8"
GRID_MAJOR = "#C9DEEE"
ZONE = "#DCEEFA"  # target band on the chart
ZONE_EDGE = "#0369A1"
INK = "#111111"
INK_2 = "#555555"
RULE = "#E4E4E4"
METAL = "#C7CDD4"
METAL_DARK = "#7D8794"

# Triage tag colours and the status colours used on the chart (text-safe on white).
TRIAGE = {"keep": "#15803D", "iterate": "#F59E0B", "kill": "#B91C1C", "undecided": "#6B7280"}
TRIAGE_INK = {"keep": "#FFFFFF", "iterate": "#111111", "kill": "#FFFFFF", "undecided": "#FFFFFF"}
STATUS = {"hit": "#15803D", "held": "#15803D", "partial": "#B45309", "miss": "#B91C1C",
          "breached": "#B91C1C", "no data": "#555555"}
STATUS_WORD = {"hit": "Hit", "held": "Held", "partial": "Partial", "miss": "Miss",
               "breached": "Breached", "no data": "No data"}
VERDICT_WORD = {"keep": "Keep", "iterate": "Iterate", "kill": "Kill", "undecided": "Undecided"}

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

# Average advance widths in em, used to fit text without a layout engine.
SANS_EM = {400: 0.50, 500: 0.52, 600: 0.54, 700: 0.55, 800: 0.56, 900: 0.58}
MONO_EM = 0.6


# --------------------------------------------------------------------------- numbers


def pts(v: float | None) -> str:
    """Net sentiment (-1..1) as signed points: +25, -14."""
    if v is None:
        return "n/a"
    p = round(v * 100)
    return f"+{p}" if p > 0 else str(p)


def pct(p: float | None) -> str:
    return "n/a" if p is None else f"{round(p * 100)}%"


def value(r: Result, v: float | None) -> str:
    return fmt(v, r.target.unit)


def target_text(r: Result) -> str:
    """'22%', 'under 60 s', 'below 6' in words that match the direction."""
    t = fmt(r.target.target, r.target.unit)
    return {"up": f"{t} or more", "down": f"{t} or less", "max": f"below {t}",
            "min": f"above {t}"}[r.target.direction]


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def post_days(report: Report) -> int:
    return max((r.post.n for r in report.results if r.post), default=0)


def figures(report: Report) -> list[tuple[str, str]]:
    """The key figures shown on every surface: (value, sentence-case label)."""
    primary = [r for r in report.primary if r.status != "no data"]
    hits = sum(1 for r in primary if r.status == "hit")
    partial = sum(1 for r in primary if r.status == "partial")
    out = [(f"{hits} of {len(primary)}", "targets hit"),
           (str(partial), "moved partway")]
    guards = report.guardrails
    if guards:
        held = sum(1 for r in guards if r.status == "held")
        out.append((f"{held} of {len(guards)}", "guardrails held"))
    s = report.sentiment
    if s.shift is not None and s.verdict != "too few":
        out.append((pts(s.shift), "feedback shift"))
    else:
        out.append((str(post_days(report)), "days of data after launch"))
    return out


# --------------------------------------------------------------------------- text fitting


def truncate(text: str, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    text = " ".join(str(text).split())
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def text_width(text: str, size: float, weight: int = 400, mono: bool = False) -> float:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return len(text) * size * em


def chars_for(width: float, size: float, weight: int = 400, mono: bool = False) -> int:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return max(1, int(width // (size * em)))


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; overflow ends in an ellipsis."""
    lines: list[str] = []
    cur = ""
    for word in str(text).split():
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word if len(word) <= max_chars else truncate(word, max_chars)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = [*lines[: max_lines - 1], truncate(" ".join(lines[max_lines - 1:]), max_chars)]
    return lines or [""]


def fit_headline(text: str, width: float, sizes: tuple[int, ...], max_lines: int,
                 weight: int = 800) -> tuple[int, list[str]]:
    """Largest size at which ``text`` fits in ``max_lines`` lines of ``width`` px; else the
    smallest size with the last line ellipsized."""
    for size in sizes:
        n = chars_for(width, size, weight)
        lines = wrap(text, n, max_lines + 1)
        if len(lines) <= max_lines and not lines[-1].endswith("…"):
            return size, lines
    size = sizes[-1]
    return size, wrap(text, chars_for(width, size, weight), max_lines)


def fit_size(text: str, width: float, start: int, minimum: int, weight: int = 900) -> int:
    """Largest font size from ``start`` down to ``minimum`` at which one line fits."""
    size = start
    while size > minimum and text_width(text, size, weight) > width:
        size -= 2
    return size


# --------------------------------------------------------------------------- fonts


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("post_launch_review").joinpath("assets", "fonts", name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = True) -> str:
    """``@font-face`` rules with the bundled OFL fonts embedded as data URIs."""
    css = ("@font-face{font-family:\"Schibsted Grotesk\";font-style:normal;"
           "font-weight:400 900;font-display:swap;src:url(data:font/woff2;base64,"
           f"{_font_b64('schibsted-grotesk.woff2')}) format(\"woff2\")}}")
    if mono:
        css += ("@font-face{font-family:\"JetBrains Mono\";font-style:normal;"
                "font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,"
                f"{_font_b64('jetbrains-mono.woff2')}) format(\"woff2\")}}")
    return css
