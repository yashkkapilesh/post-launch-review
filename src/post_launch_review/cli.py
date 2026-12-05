"""Command-line interface: ``post-launch-review prd.md metrics.csv [--feedback feedback.csv]``."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .badge import badge_markdown
from .dates import parse_date
from .engine import EngineError, Options, analyze
from .load import InputError, load_feedback, load_metrics
from .models import Report
from .prd import parse_prd
from .redact import parse_names
from .report import FORMATS, render

DEMO_DIR = Path(__file__).parent / "demo"
SEVERITY = {"keep": 0, "undecided": 1, "iterate": 1, "kill": 2}

EPILOG = """examples:
  post-launch-review --demo                                   keyless demo, bundled example
  post-launch-review prd.md metrics.csv                       review in the terminal
  post-launch-review prd.md metrics.csv --feedback fb.csv --out-dir review
  post-launch-review prd.md metrics.csv -f html -o review.html
  post-launch-review prd.md metrics.csv --fail-on kill        exit 1 when the verdict is kill
  post-launch-review prd.md --targets                         list the targets found in a PRD

exit codes: 0 ok, 1 gate failed (--fail-on), 2 usage or input error
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="post-launch-review",
        description="An open post-launch evaluation: reads the targets from your PRD, checks "
                    "them against daily metrics (before/after, effect size, trend check), "
                    "scores feedback sentiment and recommends keep, iterate or kill. "
                    "Deterministic, local, stdlib-only.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("prd", nargs="?", help="the PRD in Markdown (targets with numbers and dates)")
    p.add_argument("metrics", nargs="?", help="daily metrics CSV: date + one column per metric, "
                   "or date,metric,value")
    p.add_argument("--feedback", metavar="CSV", help="optional feedback CSV: date, text, rating")
    p.add_argument("-f", "--format", choices=FORMATS, default="text", help="stdout format")
    p.add_argument("-o", "--output", metavar="FILE", help="write the --format output to FILE")
    p.add_argument("--out-dir", metavar="DIR",
                   help="write HTML, Markdown, JSON, SVG card, text and badge into DIR")
    p.add_argument("--name", default="", help="feature name (default: the PRD title)")
    p.add_argument("--launch", metavar="DATE", help="launch date (default: from the PRD)")
    p.add_argument("--as-of", metavar="DATE", help="judge on data up to DATE (default: last day)")
    p.add_argument("--pre-days", type=int, default=28, metavar="N",
                   help="days before launch used as the baseline window (default 28)")
    p.add_argument("--settle-days", type=int, default=7, metavar="N",
                   help="days after launch left out of the after window (default 7)")
    p.add_argument("--window", type=int, default=14, metavar="N",
                   help="days averaged for the current value (default 14)")
    p.add_argument("--partial", type=float, default=0.5, metavar="F",
                   help="share of the gap that counts as partial (default 0.5)")
    p.add_argument("--redact", action="store_true",
                   help="mask emails, phone numbers and handles in quoted feedback")
    p.add_argument("--redact-names", default="", metavar="A,B",
                   help="also mask these names in quoted feedback (implies --redact)")
    p.add_argument("--no-quotes", action="store_true", help="never quote feedback comments")
    p.add_argument("--fail-on", choices=("iterate", "kill"),
                   help="exit 1 when the verdict is this or worse (iterate also fails on kill)")
    p.add_argument("--summary", metavar="FILE",
                   help="append the Markdown report to FILE (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--targets", action="store_true",
                   help="only list the targets found in the PRD and exit")
    p.add_argument("--llm", action="store_true",
                   help="optional BYOK commentary (sends aggregate results only)")
    p.add_argument("--provider", choices=("auto", "anthropic", "openai", "ollama"),
                   default="auto", help="LLM provider (default: from env vars)")
    p.add_argument("--model", help="LLM model name (or env POST_LAUNCH_REVIEW_MODEL)")
    p.add_argument("--demo", action="store_true",
                   help="run on the bundled example (no key, no network)")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    p.add_argument("-q", "--quiet", action="store_true", help="only print errors and gate result")
    p.add_argument("--version", action="version", version=f"post-launch-review {__version__}")
    return p


def _write(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def write_out_dir(report: Report, out_dir: str, stem: str = "review") -> None:
    root = Path(out_dir)
    for fmt, ext in (("html", "html"), ("md", "md"), ("json", "json"), ("svg", "svg"),
                     ("text", "txt")):
        _write(root / f"{stem}.{ext}", render(report, fmt))
    _write(root / f"{stem}.badge.md", badge_markdown(report) + "\n")


def _date_arg(value: str | None, flag: str) -> date | None:
    if not value:
        return None
    d = parse_date(value)
    if d is None:
        raise InputError(f"{flag}: not a date: {value!r} (use YYYY-MM-DD)")
    return d


def _list_targets(prd_path: str, launch: date | None) -> int:
    prd = parse_prd(prd_path, launch)
    print(f"{prd.title}: launch {prd.launch.isoformat() if prd.launch else 'unknown'}")
    for t in prd.targets:
        kind = "guardrail" if t.guardrail else "target"
        base = "" if t.baseline is None else f" from {t.baseline:g}{t.unit}"
        by = f" by {t.deadline.isoformat()}" if t.deadline else ""
        col = f" [{t.column}]" if t.column else ""
        print(f"  line {t.line:<4}{kind:<10}{t.direction:<5}{t.name}{col}{base} -> "
              f"{t.target:g}{t.unit}{by}")
    for w in prd.warnings:
        print(f"note: {w}", file=sys.stderr)
    return 0 if prd.targets else 2


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.demo:
        args.prd = str(DEMO_DIR / "prd.md")
        args.metrics = str(DEMO_DIR / "metrics.csv")
        args.feedback = args.feedback or str(DEMO_DIR / "feedback.csv")
    try:
        launch = _date_arg(args.launch, "--launch")
        as_of = _date_arg(args.as_of, "--as-of")
        if args.prd and args.targets:
            return _list_targets(args.prd, launch)
        if not args.prd or not args.metrics:
            parser.print_usage(sys.stderr)
            print("post-launch-review: error: give a PRD and a metrics CSV, or try "
                  "`post-launch-review --demo`", file=sys.stderr)
            return 2
        if not 0 < args.partial < 1 or min(args.pre_days, args.window) < 1 \
                or args.settle_days < 0:
            print("post-launch-review: error: --partial must be between 0 and 1; --pre-days "
                  "and --window at least 1; --settle-days 0 or more", file=sys.stderr)
            return 2
        prd = parse_prd(args.prd, launch)
        metrics = load_metrics(args.metrics)
        feedback = load_feedback(args.feedback) if args.feedback else None
        names = parse_names(args.redact_names)
        report = analyze(prd, metrics, feedback, Options(
            launch=launch, as_of=as_of, pre_days=args.pre_days, settle_days=args.settle_days,
            window=args.window, partial=args.partial, name=args.name,
            redact=args.redact or bool(names), redact_names=names, quotes=not args.no_quotes))
    except (InputError, EngineError, OSError) as exc:
        print(f"post-launch-review: error: {exc}", file=sys.stderr)
        return 2
    if args.llm:
        from .llm import LLMError, apply_llm

        try:
            apply_llm(report, args.provider, args.model,
                      notify=(lambda _m: None) if args.quiet else None)
        except LLMError as exc:
            print(f"post-launch-review: error: {exc}", file=sys.stderr)
            return 2

    color = (not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()
             and not args.output)
    output = render(report, args.format, color=color)
    if args.output:
        _write(args.output, output)
    elif not args.quiet:
        sys.stdout.write(output)
    if args.out_dir:
        write_out_dir(report, args.out_dir)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write(render(report, "md"))
    if args.fail_on and report.verdict != "undecided" and \
            SEVERITY[report.verdict] >= SEVERITY[args.fail_on]:
        print(f"post-launch-review: gate failed: verdict is {report.verdict}", file=sys.stderr)
        return 1
    return 0
