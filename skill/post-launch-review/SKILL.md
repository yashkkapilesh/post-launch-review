---
name: post-launch-review
description: Runs an open, deterministic post-launch evaluation. Reads the success metrics and guardrails from a PRD, checks them against a daily metrics CSV (hit / partial / miss, before/after change, effect size, pre-launch trend check) and an optional feedback CSV (sentiment shift), and recommends keep, iterate or kill with reasons. Use when asked for a post-launch review, a launch retro, "did this feature work?", "should we keep or kill X?", "did we hit the PRD targets?", or to evaluate a launch against its success metrics.
---

# post-launch-review: an open post-launch evaluation

The numbers and the verdict come from a deterministic CLI. Do not compute hits, effect sizes
or the verdict yourself: run the tool, then add commentary on top.

## 1. Run the CLI (local, no API key)

```bash
pip install post-launch-review          # stdlib only
post-launch-review prd.md metrics.csv --feedback feedback.csv -f json -o /tmp/review.json
post-launch-review prd.md metrics.csv --feedback feedback.csv --out-dir review   # HTML, card, badge
```

- Check what it found in the PRD first: `post-launch-review prd.md --targets`. If a target is
  missing or wrong, suggest rewriting the line as "Increase <metric> from <baseline> to
  <target> by <date>" and naming the metrics column in backticks.
- No launch date in the PRD? Add `--launch YYYY-MM-DD`.
- Customer comments with personal data: add `--redact` (and `--redact-names "A,B"`).
- Want to see it first? `post-launch-review --demo`.

## 2. Read the JSON

`verdict`, `score`, `finding`, `results[]` (`metric`, `status`, `baseline`, `target`,
`current`, `progress`, `change`, `ci95`, `cohens_d`, `trend_explains`, `attributable`,
`deadline_ahead`), `feedback` (`shift`, `verdict`, `rising_words`, `complaints`),
`reasons`, `next_steps`, `warnings`.

## 3. Write the review (your value-add)

Lead with the finding and the verdict. Then:

1. **What the launch did**: the targets it hit and the ones it moved, in plain numbers.
2. **What the data cannot tell**: targets where `trend_explains` is true, deadlines still
   ahead, short windows, unmatched targets in `warnings`.
3. **Customers**: the sentiment shift and the rising words that show up in complaints.
4. **Next**: two or three steps from `next_steps`, made specific to the team (an experiment,
   a fix, a date to re-run the review).

Rules: never change the CLI's verdict or numbers; if you disagree with a threshold, say so and
suggest `--partial`, `--window` or `--pre-days`. Critique the feature and the evidence, never
people. Do not paste customer quotes outside the report unless asked.

## Fallback if the CLI cannot be installed

Say clearly that this is a manual estimate, then:
1. List each PRD target with its baseline, target and deadline.
2. "Now" = mean of the last 14 days up to the deadline. Hit if it meets the target; partial if
   it covered half the gap from baseline; else miss.
3. Compare the 28 days before launch with the days after (skip the first week). If the metric
   was already trending the same way before launch, do not credit the launch.
4. Verdict: average hit 1 / partial 0.5 / miss 0. Keep at 0.75+ with no guardrail breached,
   kill at 0.25 or less with nothing moving beyond trend, otherwise iterate.
