import json
import re

from post_launch_review.badge import badge_url, message
from post_launch_review.load import parse_feedback_text, parse_metrics_text
from post_launch_review.report import render
from post_launch_review.report.common import fit_headline, truncate, wrap

from helpers import ROOT, example_report


def test_html_has_csp_and_no_script():
    html = render(example_report(), "html")
    assert "default-src 'none'" in html and "<script" not in html
    assert "font-src data:" in html and "prefers-color-scheme:dark" in html


def test_html_escapes_input():
    r = example_report(name='<img src=x onerror=alert(1)>')
    html = render(r, "html")
    svg = render(r, "svg")
    assert "<img src=x" not in html and "<img src=x" not in svg
    assert "&lt;img" in html


def test_svg_card_size_and_fonts():
    svg = render(example_report(), "svg")
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630"')
    assert "data:font/woff2;base64" in svg and "http://" not in svg.replace("http://www.w3.org", "")


def test_json_valid():
    d = json.loads(render(example_report(), "json"))
    assert d["verdict"] == "iterate" and len(d["results"]) == 5 and d["results"][0]["trace"]


def test_markdown_escapes_pipes():
    md = render(example_report(name="a|b"), "md")
    assert "a\\|b" in md


def test_text_fits_80_columns():
    for line in render(example_report(), "text").splitlines():
        assert len(line) <= 80, line


def test_text_no_ansi_without_color():
    assert "\033[" not in render(example_report(), "text")
    assert "\033[" in render(example_report(), "text", color=True)


def test_badge():
    r = example_report()
    assert message(r) == "iterate · 1 of 4 targets hit"
    assert badge_url(r).endswith("-orange") and " " not in badge_url(r)


def test_text_fitting():
    assert truncate("hello world", 5) == "hell…"
    assert wrap("one two three four", 7, 2) == ["one two", "three…"]
    size, lines = fit_headline("a " * 80, 400, (56, 40), 2)
    assert size == 40 and len(lines) == 2 and lines[-1].endswith("…")


def test_examples_up_to_date():
    out = ROOT / "examples" / "output"
    assert (out / "review.json").read_text() == render(example_report(), "json")


def test_demo_copy_matches_examples():
    for name in ("prd.md", "metrics.csv", "feedback.csv"):
        assert (ROOT / "src/post_launch_review/demo" / name).read_bytes() == \
            (ROOT / "examples" / name).read_bytes()


def test_long_metrics_format():
    m = parse_metrics_text("date,metric,value\n2026-01-01,Signups,4\n2026-01-02,Signups,5\n")
    assert list(m.series) == ["signups"] and len(m.series["signups"]) == 2


def test_feedback_aliases_and_bad_rows():
    fb = parse_feedback_text("Created At,Review,Stars\n2026-01-01,great,5\nnope,bad,1\n")
    assert len(fb.comments) == 1 and fb.comments[0].rating == 5 and fb.warnings


def test_no_model_ids_in_outputs():
    html = render(example_report(), "html")
    assert not re.search(r"(claude|gpt)" + "-", html)
