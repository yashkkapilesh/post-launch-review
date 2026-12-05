from datetime import date

from post_launch_review import stats
from post_launch_review.engine import dice, fmt, match_columns, tokens
from post_launch_review.models import Comment, Target
from post_launch_review.sentiment import score, themes

from helpers import example_report, quick, series_csv


def test_example_verdict_and_statuses():
    r = example_report()
    assert r.verdict == "iterate" and r.score == 0.5
    assert [x.status for x in r.results] == ["partial", "hit", "partial", "miss", "held"]
    assert r.hero == "1 of 4" and r.hero in r.title


def test_example_trend_check_flags_orders():
    r = example_report()
    orders = r.results[3]
    assert orders.trend_explains and not orders.attributable
    assert r.results[1].attributable


def test_example_is_deterministic():
    from post_launch_review.report import render

    assert render(example_report(), "json") == render(example_report(), "json")


def test_percent_column_scaled():
    r = example_report()
    assert 19 < r.results[0].current < 22


def test_hit_keep():
    r = quick("- Increase signups from 10 to 12", series_csv("signups", 10, 13))
    assert r.results[0].status == "hit" and r.verdict == "keep"


def test_miss_kill():
    r = quick("- Increase signups from 10 to 20", series_csv("signups", 10, 10))
    assert r.results[0].status == "miss" and r.verdict == "kill"


def test_partial_iterate():
    r = quick("- Increase signups from 10 to 14", series_csv("signups", 10, 12.5))
    assert r.results[0].status == "partial" and r.verdict == "iterate"


def test_partial_threshold_option():
    r = quick("- Increase signups from 10 to 14", series_csv("signups", 10, 12.5), partial=0.8)
    assert r.results[0].status == "miss"


def test_down_direction():
    r = quick("- Reduce load time from 5 s to 3 s", series_csv("load_time", 5, 2.5))
    assert r.results[0].status == "hit"


def test_guardrail_breach_blocks_keep():
    csv = "date,signups,errors\n" + "\n".join(
        f"2026-{m:02d}-{d:02d},{10 if m < 9 or d < 15 else 13},{1 if m < 9 or d < 15 else 5}"
        for m, d in [(8, x) for x in range(10, 32)] + [(9, x) for x in range(1, 31)] + [(10, x) for x in range(1, 31)])
    r = quick("- Increase signups from 10 to 12\n- Guardrail: errors stay below 2", csv)
    assert r.results[1].status == "breached" and r.verdict == "iterate"
    assert r.next_steps[0].startswith("Fix the guardrail")


def test_trend_explains_rising_series():
    r = quick("- Increase signups from 10 to 30", series_csv("signups", 10, 10, slope=0.1))
    assert r.results[0].trend_explains and not r.results[0].attributable


def test_no_matching_column():
    r = quick("- Increase happiness from 1 to 2", series_csv("signups", 10, 10))
    assert r.results[0].status == "no data" and r.verdict == "undecided"
    assert any("no metrics column" in w for w in r.warnings)


def test_matching_by_tokens():
    t = [Target(name="orders per weekly active user", direction="up", target=1)]
    assert match_columns(t, ["orders_per_wau", "checkout_seconds"])[0] == ("orders_per_wau", "name")
    assert dice(tokens("WAU"), tokens("weekly active users")) == 1.0


def test_deadline_ahead_marked_early():
    r = quick("- Increase signups from 10 to 12 by 2027-01-01", series_csv("signups", 10, 13))
    assert r.results[0].early


def test_as_of_cuts_data():
    r = quick("- Increase signups from 10 to 12", series_csv("signups", 10, 13), as_of=date(2026, 9, 20))
    assert r.as_of == date(2026, 9, 20)


def test_fmt_numbers():
    assert fmt(22.0, "%") == "22%" and fmt(55.39, "s") == "55.4 s" and fmt(12400) == "12,400"
    assert fmt(None) == "n/a"


def test_stats():
    assert stats.mean([1, 2, 3]) == 2 and stats.sd([1]) is None
    assert abs(stats.slope([1, 2, 3], [2, 4, 6]) - 2) < 1e-9
    lo, hi = stats.welch_ci([1, 2, 3, 4], [5, 6, 7, 8])
    assert lo < 4 < hi
    assert stats.cohens_d([1, 2, 3], [4, 5, 6]) > 0.8 and stats.effect_label(0.9) == "large"


def test_sentiment_with_negation():
    assert score("love it, so fast") > 0
    assert score("this is not good") < 0
    assert score("the button is blue") == 0


def test_themes_rising():
    before = [Comment(day=date(2026, 1, 1), text="fine") for _ in range(5)]
    after = [Comment(day=date(2026, 2, 1), text="duplicate items") for _ in range(4)]
    assert themes(before, after)[0][0] == "duplicate"


def test_example_feedback():
    s = example_report().sentiment
    assert s.verdict == "better" and s.shift > 0.3 and s.complaints and s.praise


def test_redaction_in_quotes():
    from post_launch_review.redact import redact

    assert redact("mail sam@example.com or +1 415 555 0182, Sam", ["Sam"]) == \
        "mail [email] or [phone], [name]"
