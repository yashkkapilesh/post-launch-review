# Contributing to post-launch-review

Thanks for helping launch reviews actually happen. Contributions of every size are welcome: a
PRD phrasing the parser misses, a metrics export it cannot read, a sentiment word, a bug report
with a made-up three-line example.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/post-launch-review && cd post-launch-review
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
post-launch-review --demo
```

Runtime code must stay **standard library only** (Python 3.10+). `pytest` and `ruff` are
dev-only.

## Run the checks

```bash
ruff check .
python -m pytest -q
# if your change affects output, regenerate the committed examples:
cd examples && post-launch-review prd.md metrics.csv --feedback feedback.csv -q --out-dir output
```

If the HTML or card changes, refresh `docs/report.png` and `docs/card.png` (1280×800 and
1200×630 at device scale factor 2) with Playwright or any browser. To record a terminal demo,
run `vhs docs/demo.tape` ([vhs](https://github.com/charmbracelet/vhs)).

The bundled demo (`src/post_launch_review/demo/`) is a copy of the three files in `examples/`;
a test fails if they drift.

## Project layout

| Module | What it does |
|---|---|
| `prd.py` | Finds the launch date and the **target phrasings** (bullets and tables) in a PRD |
| `dates.py` | ISO, month-name, quarter and relative dates |
| `load.py` | Metrics CSV (wide or long) and feedback CSV, header aliases |
| `engine.py` | Column matching, windows, hit/partial/miss, effect size, trend check, verdict, wording |
| `sentiment.py` | The **word lists** and the before/after comparison |
| `report/chart.py` | The clipboard chart (shared by the HTML report and the card) |
| `report/` | Text, Markdown, JSON, HTML report and SVG card |
| `llm.py` | Optional BYOK commentary |

## How to add a rule

- **A target phrasing**: add the words to `UP_WORDS`, `DOWN_WORDS`, `LESS` or `MORE` in
  `prd.py` (or a new pattern in `parse_target`), then a test in `tests/test_prd.py` with the
  exact line.
- **A sentiment word**: add it to `POSITIVE` or `NEGATIVE` in `sentiment.py` and a test.
- **A column alias**: add it to `DATE_HEADERS`, `TEXT_HEADERS` or `RATING_HEADERS` in
  `load.py`, or a synonym to `SYNONYMS` in `engine.py` for metric matching.
- **A verdict rule**: change `decide()` in `engine.py`, document it in the README table and
  the report's method section, and add a test with hand-checked numbers.

Keep wording kind and specific: critique the feature and the evidence, never people.

## Style

Small functions, type hints, no new dependencies, sentence case in all user-facing text.
