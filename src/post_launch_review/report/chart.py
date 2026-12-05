"""The signature object: a patient chart on a clipboard.

A clipboard holds one chart sheet. The form header names the feature, the launch day and the
day it was charted. Each target is a vitals strip: the metric's daily trace across the same
time axis (pre-launch window to the evaluation day), its target band shaded, the launch as a
dashed vertical line through every strip, and today's reading as a dot in the status colour.
A triage tag (keep green, iterate amber, kill red) hangs from the clip on a string.

The SVG uses CSS classes, not colours, so the HTML report can theme it for light and dark and
the share card can give it fixed colours (:data:`CARD_CSS`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

from ..models import Report, Result
from .common import (
    BLUE_DEEP,
    GRID_MAJOR,
    GRID_MINOR,
    INK,
    INK_2,
    METAL,
    METAL_DARK,
    SHEET,
    STATUS,
    STATUS_WORD,
    TRIAGE,
    TRIAGE_INK,
    VERDICT_WORD,
    ZONE,
    ZONE_EDGE,
    chars_for,
    truncate,
    value,
    wrap,
)

CARD_CSS = f"""
.board{{fill:{BLUE_DEEP}}}
.paper{{fill:{SHEET}}}
.paper-edge{{fill:#D9E3EA}}
.clip{{fill:{METAL}}}.clip2{{fill:{METAL_DARK}}}.clip3{{fill:#E9EDF1}}
.gmin{{stroke:{GRID_MINOR};stroke-width:1}}.gmaj{{stroke:{GRID_MAJOR};stroke-width:1}}
.formt{{fill:{INK};font-weight:800}}
.lab{{fill:{INK_2}}}.val{{fill:{INK};font-weight:600}}
.fline{{stroke:{INK};stroke-width:1}}
.zone{{fill:{ZONE}}}.tline{{stroke:{ZONE_EDGE};stroke-width:1.25;stroke-dasharray:5 4}}
.tlab{{fill:{ZONE_EDGE};font-weight:600;paint-order:stroke;stroke:{ZONE};stroke-width:3px;stroke-linejoin:round}}
.trace{{stroke:{INK};stroke-width:1.75;fill:none;stroke-linejoin:round;stroke-linecap:round}}
.proj{{stroke:{STATUS['partial']};stroke-width:1.5;stroke-dasharray:2 3}}
.projl{{fill:{STATUS['partial']};font-weight:700;paint-order:stroke;stroke:{SHEET};stroke-width:4px;stroke-linejoin:round}}
.launch{{stroke:{INK};stroke-width:1.25;stroke-dasharray:3 4}}
.launchl{{fill:{INK};font-weight:700}}
.name{{fill:{INK};font-weight:700}}.sub{{fill:{INK_2}}}
.srule{{stroke:#D5DEE5;stroke-width:1}}
.s-hit,.s-held{{fill:{STATUS['hit']}}}.s-partial{{fill:{STATUS['partial']}}}
.s-miss,.s-breached{{fill:{STATUS['miss']}}}.s-no-data{{fill:{STATUS['no data']}}}
.dot{{stroke:{SHEET};stroke-width:2}}
.string{{stroke:#2B2B2B;stroke-width:1.5;fill:none}}
.eyelet{{fill:{SHEET};stroke:#8A6A2A;stroke-width:3}}
.tag-keep{{fill:{TRIAGE['keep']}}}.tag-iterate{{fill:{TRIAGE['iterate']}}}
.tag-kill{{fill:{TRIAGE['kill']}}}.tag-undecided{{fill:{TRIAGE['undecided']}}}
.ti-keep,.ti-kill,.ti-undecided{{fill:{TRIAGE_INK['keep']}}}.ti-iterate{{fill:{TRIAGE_INK['iterate']}}}
.tagrule-keep,.tagrule-kill,.tagrule-undecided{{stroke:#FFFFFF;stroke-opacity:.5}}
.tagrule-iterate{{stroke:#111111;stroke-opacity:.35}}
"""

TAG_W = 128
TAG_H = 168
TAG_SPACE = 124  # room left of the board for the part of the tag that hangs outside


@dataclass
class Geometry:
    width: float  # total width of the drawing, tag included
    font: float = 15
    strip: float = 76
    max_strips: int = 6
    header: bool = True
    tag_left: bool = True


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def _short(d: date) -> str:
    return f"{d.day} {d.strftime('%b')}"


def strips_for(report: Report, n: int) -> list[Result]:
    """Primary targets first (in PRD order), then guardrails, at most ``n``."""
    rs = [r for r in report.results if r.trace]
    primary = [r for r in rs if not r.target.guardrail]
    guards = [r for r in rs if r.target.guardrail]
    return (primary + guards)[:n]


def _strip(r: Result, x0: float, y0: float, w: float, h: float, lw: float, d0: date,
           d1: date, f: float) -> str:
    """One vitals strip: label column at x0, plot from x0 + lw to x0 + w."""
    out: list[str] = []
    px, pw = x0 + lw + 12, w - lw - 12
    top, bot = y0 + 10, y0 + h - 12
    span = max(1, (d1 - d0).days)

    def X(d: date) -> float:
        return px + (d - d0).days / span * pw

    vals = [v for _d, v in r.trace] + [r.target.target]
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-9:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.14
    lo, hi = lo - pad, hi + pad

    def Y(v: float) -> float:
        return bot - (v - lo) / (hi - lo) * (bot - top)

    # graph-paper grid inside the plot only
    step = 12
    gx = px
    i = 0
    while gx <= px + pw + 0.1:
        cls = "gmaj" if i % 5 == 0 else "gmin"
        out.append(f'<line class="{cls}" x1="{gx:.1f}" y1="{top:.1f}" x2="{gx:.1f}" y2="{bot:.1f}"/>')
        gx += step
        i += 1
    gy = bot
    i = 0
    while gy >= top - 0.1:
        cls = "gmaj" if i % 5 == 0 else "gmin"
        out.append(f'<line class="{cls}" x1="{px:.1f}" y1="{gy:.1f}" x2="{px + pw:.1f}" y2="{gy:.1f}"/>')
        gy -= step
        i += 1
    # target band
    ty = Y(r.target.target)
    if r.target.direction in ("up", "min"):
        zy, zh = top, max(0.0, ty - top)
    else:
        zy, zh = ty, max(0.0, bot - ty)
    out.append(f'<rect class="zone" x="{px:.1f}" y="{zy:.1f}" width="{pw:.1f}" height="{zh:.1f}"/>')
    out.append(f'<line class="tline" x1="{px:.1f}" y1="{ty:.1f}" x2="{px + pw:.1f}" y2="{ty:.1f}"/>')
    # trace
    pts = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in r.trace if d0 <= d <= d1)
    if pts:
        out.append(f'<polyline class="trace" points="{pts}"/>')
    # the pre-launch trend carried forward, when it explains the change
    if r.trend_explains and r.pre_slope is not None and r.pre and r.pre.mean is not None \
            and r.pre.start and r.pre.end:
        mid = r.pre.start + (r.pre.end - r.pre.start) / 2
        a, b = r.pre.start, min(r.evaluated or d1, d1)
        ya = r.pre.mean + r.pre_slope * (a - mid).days
        yb = r.pre.mean + r.pre_slope * (b - mid).days
        out.append(f'<line class="proj" x1="{X(a):.1f}" y1="{Y(ya):.1f}" x2="{X(b):.1f}" '
                   f'y2="{Y(yb):.1f}"/>')
        out.append(f'<text class="projl" x="{X(b) - 10:.1f}" y="{max(top + f - 4, Y(yb) - 7):.1f}" '
                   f'font-size="{f - 3:.0f}" text-anchor="end">old trend</text>')
    # target label, placed on the side of the line away from the trace's end
    tl = "target" if not r.target.guardrail else "limit"
    above = r.target.direction in ("up", "min")
    ly = ty - 5 if above and ty - top > f else ty + f if not above and bot - ty > f else ty - 5
    out.append(f'<text class="tlab" x="{px + 6:.1f}" y="{ly:.1f}" font-size="{f - 3:.0f}">'
               f'{tl} {_e(value(r, r.target.target))}</text>')
    # current reading
    if r.current is not None and r.evaluated is not None:
        cx, cy = X(min(r.evaluated, d1)), Y(r.current)
        cls = "s-" + r.status.replace(" ", "-")
        out.append(f'<circle class="dot {cls}" cx="{cx:.1f}" cy="{cy:.1f}" r="5.5"/>')
    # labels: the name on up to two lines, then the status word and today's reading
    name = r.target.name[:1].upper() + r.target.name[1:]
    lines = wrap(name, chars_for(lw - 4, f, 700), 2)
    for k, line in enumerate(lines):
        out.append(f'<text class="name" x="{x0:.1f}" y="{y0 + f + 4 + k * (f + 3):.1f}" '
                   f'font-size="{f:.0f}">{_e(line)}</text>')
    sy = y0 + f + 4 + len(lines) * (f + 3) + 4
    word = STATUS_WORD[r.status]
    now = f"{value(r, r.current)} now"
    out.append(f'<text class="s-{r.status.replace(" ", "-")}" x="{x0:.1f}" y="{sy:.1f}" '
               f'font-size="{f - 1:.0f}" font-weight="800">{_e(word)}'
               f'<tspan class="sub" dx="8" font-weight="400" font-size="{f - 3:.0f}">'
               f'{_e(truncate(now, chars_for(lw - len(word) * f * 0.6 - 12, f - 3)))}</tspan></text>')
    out.append(f'<line class="srule" x1="{x0:.1f}" y1="{y0 + h:.1f}" x2="{x0 + w:.1f}" y2="{y0 + h:.1f}"/>')
    return "".join(out)


def tag(report: Report, cx: float, top: float, f: float, angle: float = -7) -> str:
    """The triage tag, hung by its eyelet at (cx, top + 22)."""
    v = report.verdict
    w, h = TAG_W, TAG_H
    x, y = cx - w / 2, top
    shape = (f"M{x + 18:.1f},{y:.1f} L{x + w - 18:.1f},{y:.1f} L{x + w:.1f},{y + 18:.1f} "
             f"L{x + w:.1f},{y + h:.1f} L{x:.1f},{y + h:.1f} L{x:.1f},{y + 18:.1f} Z")
    charted = f"{_short(report.as_of)} {report.as_of.year}" if report.as_of else ""
    word = VERDICT_WORD[v]
    size = min(36, int((w - 26) / (len(word) * 0.6)))
    return (f'<g transform="rotate({angle} {cx:.1f} {y + 22:.1f})">'
            f'<path class="tag-{v}" d="{shape}"/>'
            f'<circle class="eyelet" cx="{cx:.1f}" cy="{y + 22:.1f}" r="7"/>'
            f'<text class="ti-{v}" x="{x + 14:.1f}" y="{y + 62:.1f}" font-size="{f - 2:.0f}" '
            f'font-weight="600">Triage</text>'
            f'<text class="ti-{v}" x="{x + 12:.1f}" y="{y + 62 + size + 4:.1f}" '
            f'font-size="{size}" font-weight="900" letter-spacing="-1">{_e(word)}</text>'
            f'<line class="tagrule-{v}" x1="{x + 14:.1f}" y1="{y + 118:.1f}" x2="{x + w - 14:.1f}" '
            f'y2="{y + 118:.1f}"/>'
            f'<text class="ti-{v}" x="{x + 14:.1f}" y="{y + 140:.1f}" font-size="{f - 3:.0f}">'
            f'Score {report.score:.2f}</text>'
            f'<text class="ti-{v}" x="{x + 14:.1f}" y="{y + 158:.1f}" font-size="{f - 3:.0f}">'
            f'{_e(charted)}</text></g>')


def clipboard(report: Report, g: Geometry) -> tuple[str, float, float]:
    """Return (svg body, width, height). Origin at (0, 0); the clip pokes above y=0 by 0."""
    f = g.font
    strips = strips_for(report, g.max_strips)
    bx = TAG_SPACE if g.tag_left else 0
    bw = g.width - bx
    paper_x, paper_w = bx + 16, bw - 32
    inner_x, inner_w = paper_x + 24, paper_w - 48
    y = 0.0
    clip_h = 46
    paper_top = clip_h - 6
    cur = paper_top + 34
    out: list[str] = []
    body: list[str] = []
    if g.header:
        body.append(f'<text class="formt" x="{inner_x:.1f}" y="{cur:.1f}" font-size="{f + 3:.0f}">'
                    'Post-launch chart</text>')
        cur += 18
        fields = [("Feature", report.settings.get("name") or report.prd.title, 0.5),
                  ("Launched", report.launch.isoformat() if report.launch else "n/a", 0.25),
                  ("Charted", report.as_of.isoformat() if report.as_of else "n/a", 0.25)]
        fx = inner_x
        for label, val, share in fields:
            fw = inner_w * share - (16 if share < 0.5 else 24)
            body.append(f'<text class="lab" x="{fx:.1f}" y="{cur + f - 2:.1f}" '
                        f'font-size="{f - 3:.0f}">{_e(label)}</text>')
            body.append(f'<text class="val" x="{fx:.1f}" y="{cur + 2 * f + 4:.1f}" '
                        f'font-size="{f:.0f}">{_e(truncate(str(val), chars_for(fw, f, 600)))}'
                        "</text>")
            body.append(f'<line class="fline" x1="{fx:.1f}" y1="{cur + 2 * f + 10:.1f}" '
                        f'x2="{fx + fw:.1f}" y2="{cur + 2 * f + 10:.1f}"/>')
            fx += inner_w * share
        cur += 2 * f + 34
    lw = min(230.0, max(140.0, inner_w * 0.36))
    if report.launch and report.as_of and strips:
        pre = int(report.settings.get("pre_days", 28))
        d0 = report.launch - timedelta(days=pre)
        d1 = max(r.evaluated for r in strips if r.evaluated) or report.as_of
        plot_x = inner_x + lw + 12
        plot_w = inner_w - lw - 12
        lx = plot_x + (report.launch - d0).days / max(1, (d1 - d0).days) * plot_w
        body.append(f'<text class="launchl" x="{lx + 6:.1f}" y="{cur + f - 4:.1f}" '
                    f'font-size="{f - 3:.0f}">Launch {_e(_short(report.launch))}</text>')
        body.append(f'<text class="lab" x="{plot_x:.1f}" y="{cur + f - 4:.1f}" '
                    f'font-size="{f - 3:.0f}">{_e(_short(d0))}</text>')
        body.append(f'<text class="lab" x="{plot_x + plot_w:.1f}" y="{cur + f - 4:.1f}" '
                    f'font-size="{f - 3:.0f}" text-anchor="end">{_e(_short(d1))}</text>')
        cur += f + 4
        s_top = cur
        for r in strips:
            body.append(_strip(r, inner_x, cur, inner_w, g.strip, lw, d0, d1, f))
            cur += g.strip
        body.append(f'<line class="launch" x1="{lx:.1f}" y1="{s_top - f - 2:.1f}" x2="{lx:.1f}" '
                    f'y2="{cur:.1f}"/>')
    else:
        body.append(f'<text class="sub" x="{inner_x:.1f}" y="{cur + f:.1f}" font-size="{f:.0f}">'
                    'No target could be matched to a metrics column.</text>')
        cur += 2 * f
    paper_bottom = cur + 24
    board_h = paper_bottom + 16
    out.append(f'<rect class="board" x="{bx:.1f}" y="{y + 12:.1f}" width="{bw:.1f}" '
               f'height="{board_h - 12:.1f}" rx="16"/>')
    out.append(f'<rect class="paper-edge" x="{paper_x + 3:.1f}" y="{paper_top + 3:.1f}" '
               f'width="{paper_w:.1f}" height="{paper_bottom - paper_top:.1f}"/>')
    out.append(f'<rect class="paper" x="{paper_x:.1f}" y="{paper_top:.1f}" width="{paper_w:.1f}" '
               f'height="{paper_bottom - paper_top:.1f}"/>')
    out.extend(body)
    # the clip
    cw = min(200.0, bw * 0.38)
    cx = bx + bw / 2
    out.append(f'<rect class="clip2" x="{cx - cw / 2:.1f}" y="2" width="{cw:.1f}" height="{clip_h:.1f}" '
               'rx="10"/>')
    out.append(f'<rect class="clip" x="{cx - cw / 2 + 4:.1f}" y="0" width="{cw - 8:.1f}" '
               f'height="{clip_h - 6:.1f}" rx="8"/>')
    out.append(f'<rect class="clip3" x="{cx - cw / 2 + 18:.1f}" y="8" width="{cw - 36:.1f}" '
               'height="6" rx="3"/>')
    out.append(f'<circle class="clip2" cx="{cx:.1f}" cy="27" r="6"/>')
    # string and tag
    if g.tag_left:
        tcx, ttop = TAG_W / 2, 108.0
        out.append(f'<path class="string" d="M{cx - 10:.1f},27 C{cx - 200:.1f},20 '
                   f'{tcx + 30:.1f},10 {tcx + 2:.1f},{ttop + 20:.1f}"/>')
        out.append(tag(report, tcx, ttop, f))
    return "".join(out), g.width, board_h
