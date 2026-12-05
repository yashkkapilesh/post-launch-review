"""Renderers: terminal text, Markdown, JSON, HTML report, SVG share card and badge."""

from __future__ import annotations

from ..badge import badge_markdown
from ..models import Report

FORMATS = ("text", "md", "json", "html", "svg", "badge")


def render(report: Report, fmt: str, color: bool = False) -> str:
    if fmt == "text":
        from .text import render_text

        return render_text(report, color=color)
    if fmt == "md":
        from .markdown import render_markdown

        return render_markdown(report)
    if fmt == "json":
        from .jsonout import render_json

        return render_json(report)
    if fmt == "html":
        from .html import render_html

        return render_html(report)
    if fmt == "svg":
        from .card import render_svg

        return render_svg(report)
    if fmt == "badge":
        return badge_markdown(report) + "\n"
    raise ValueError(f"unknown format: {fmt}")
