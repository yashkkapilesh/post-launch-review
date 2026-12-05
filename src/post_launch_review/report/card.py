"""SVG share card (1200x630): the finding on the left, the clipboard chart on the right.
Self-contained: fonts embedded as data URIs, no external images, every string from the input
escaped and fitted with an ellipsis."""

from __future__ import annotations

from html import escape

from ..models import Report
from .chart import CARD_CSS, Geometry, clipboard
from .common import (
    BLUE,
    FIELD_INK,
    FIELD_INK_2,
    FIELD_RULE,
    REPO,
    SANS,
    TOOL,
    chars_for,
    figures,
    fit_headline,
    fit_size,
    font_face_css,
    truncate,
)

W, H, M = 1200, 630, 64
PX = 584  # left edge of the picture (the tag hangs here)
PW = W - M - PX + 24  # picture width; the board runs 24px into the right margin
TEXT_W = PX - M - 40


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def label_line(report: Report) -> str:
    name = report.settings.get("name") or report.prd.title
    return f"Post-launch review of {name}"


def render_svg(report: Report) -> str:
    hero = report.hero
    tail = str(report.settings.get("tail", ""))
    hero_size = fit_size(hero, TEXT_W, 160, 96, 900)
    size, lines = fit_headline(tail, TEXT_W, (56, 52, 48, 44, 40), 2)
    top = truncate(label_line(report), chars_for(TEXT_W, 24, 700))
    head_y = 352
    headline = "".join(
        f'<text x="{M}" y="{head_y + i * (size + 4)}" font-size="{size}" font-weight="800" '
        f'fill="{FIELD_INK}" letter-spacing="-1">{_e(line)}</text>' for i, line in enumerate(lines))
    figs = figures(report)[1:4]
    col = TEXT_W // 3
    fig_y = 492 if len(lines) == 2 else 444
    figure_svg = "".join(
        f'<text x="{M + i * col}" y="{fig_y}" font-size="40" font-weight="800" fill="{FIELD_INK}" '
        f'letter-spacing="-0.5">{_e(v)}</text>'
        f'<text x="{M + i * col}" y="{fig_y + 28}" font-size="18" fill="{FIELD_INK_2}">'
        f'{_e(truncate(lab, chars_for(col - 20, 18)))}</text>'
        for i, (v, lab) in enumerate(figs))
    rules = "".join(
        f'<line x1="{M + i * col - 20}" y1="{fig_y - 40}" x2="{M + i * col - 20}" '
        f'y2="{fig_y + 34}" stroke="{FIELD_RULE}" stroke-width="1.5"/>' for i in range(1, len(figs)))
    body, _w, _h = clipboard(report, Geometry(width=PW, font=14, strip=70, max_strips=4))
    label = f"{report.title} {label_line(report)}."
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{_e(label)}">
<title>{_e(label)}</title>
<style>{font_face_css(mono=False)}{CARD_CSS}</style>
<rect width="{W}" height="{H}" fill="{BLUE}"/>
<g font-family='{SANS}'>
<text x="{M}" y="100" font-size="24" font-weight="700" fill="{FIELD_INK}">{_e(top)}</text>
<text x="{M}" y="270" font-size="{hero_size}" font-weight="900" fill="{FIELD_INK}" letter-spacing="-4">{_e(hero)}</text>
{headline}
{rules}
{figure_svg}
<text x="{M}" y="{H - M + 8}" font-size="20" fill="{FIELD_INK}"><tspan font-weight="700">{TOOL}</tspan><tspan dx="16" fill="{FIELD_INK_2}">Part of the PM tools family</tspan><tspan dx="16" fill="{FIELD_INK_2}">{REPO}</tspan></text>
<g transform="translate({PX} 40)">{body}</g>
</g>
</svg>
"""
