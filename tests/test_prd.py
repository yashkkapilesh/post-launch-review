from datetime import date

from post_launch_review.dates import parse_date
from post_launch_review.prd import parse_prd_text, parse_target

L = date(2026, 9, 15)


def test_from_to_percent_with_column():
    t = parse_target("- Increase 30-day repeat rate (`repeat_rate_30d`) from 18% to 22% by 2026-11-15", L)
    assert (t.name, t.baseline, t.target, t.unit, t.direction) == ("30-day repeat rate", 18, 22, "%", "up")
    assert t.column == "repeat_rate_30d" and t.deadline == date(2026, 11, 15)


def test_reduce_to_under():
    t = parse_target("- Reduce median checkout time from 94 s to under 60 s by Nov 15, 2026", L)
    assert t.direction == "down" and t.target == 60 and t.baseline == 94 and t.unit == "s"


def test_colon_form_and_quarter():
    t = parse_target("- Reorder adoption: 25% of weekly active users by Q4 2026", L)
    assert t.name == "Reorder adoption" and t.target == 25 and t.deadline == date(2026, 12, 31)


def test_guardrail_label():
    t = parse_target("- Guardrail: support tickets per 1k orders stay below 6", L)
    assert t.guardrail and t.direction == "max" and t.target == 6
    assert t.name == "support tickets per 1k orders"


def test_relative_deadline():
    t = parse_target("- Orders per user 1.4 -> 1.7 within 60 days of launch", L)
    assert t.deadline == date(2026, 11, 14) and t.baseline == 1.4


def test_k_suffix():
    t = parse_target("- Grow WAU to 12k by end of October 2026", L)
    assert t.target == 12000 and t.deadline == date(2026, 10, 31)


def test_downish_name_defaults_down():
    t = parse_target("- p95 latency: 800 ms", L)
    assert t.direction == "down"


def test_line_without_number_ignored():
    assert parse_target("- Make customers happy", L) is None


def test_table_targets():
    prd = parse_prd_text("# PRD: Thing\nLaunch date: 2026-09-15\n## Success metrics\n"
                         "| Metric | Baseline | Target | By | Type |\n|---|---|---|---|---|\n"
                         "| Activation | 32% | 40% | 2026-11-30 | |\n"
                         "| Error rate | 1.2 | < 2 | | guardrail |\n")
    assert prd.title == "Thing"
    a, b = prd.targets
    assert a.direction == "up" and a.target == 40 and a.deadline == date(2026, 11, 30)
    assert b.guardrail and b.direction == "max"


def test_launch_from_front_matter():
    prd = parse_prd_text("---\ntitle: Search v2\nlaunch: 2026-03-01\n---\n## Goals\n- Increase CTR from 3% to 4%\n")
    assert prd.launch == date(2026, 3, 1) and prd.title == "Search v2" and len(prd.targets) == 1


def test_missing_launch_and_targets_warn():
    prd = parse_prd_text("# Nothing here\n\nJust prose.\n")
    assert prd.launch is None and not prd.targets and len(prd.warnings) == 2


def test_only_metric_sections_parsed():
    prd = parse_prd_text("# X\nLaunch date: 2026-09-15\n## Problem\n- Users wait 94 s today\n"
                         "## Success metrics\n- Reduce wait time from 94 s to 60 s\n")
    assert len(prd.targets) == 1


def test_parse_dates():
    assert parse_date("Sep 15, 2026") == date(2026, 9, 15)
    assert parse_date("15 September 2026") == date(2026, 9, 15)
    assert parse_date("2026/09/15") == date(2026, 9, 15)
    assert parse_date("Q1 2027") == date(2027, 3, 31)
    assert parse_date("soon") is None
