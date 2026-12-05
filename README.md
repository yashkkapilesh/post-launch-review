# post-launch-review

post-launch-review checks a launch against the targets its PRD promised and says keep,
iterate or kill, with the reasons. It is for PMs who know they should run a post-launch
review and rarely get to it.

[![CI](https://github.com/yashkkapilesh/post-launch-review/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/post-launch-review/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Post-launch review: iterate · 1 of 4 targets hit](https://img.shields.io/badge/post--launch%20review-iterate%20%C2%B7%201%20of%204%20targets%20hit-orange)](examples/output/review.md)

![Share card: Quick Reorder hit 1 of 4 targets, with the patient chart on a clipboard and an amber iterate triage tag](examples/output/review.svg)

![The HTML report: the finding, key figures and the clipboard chart with one vitals strip per target](docs/report.png)

## What's New

- **v0.1.0 (2026-12-05)**: first release. CLI, HTML report, SVG share card, badge, GitHub
  Action gate, Agent Skill, optional BYOK commentary. See the [CHANGELOG](CHANGELOG.md).

## Why

Every PRD ends with success metrics: "increase repeat purchases from 18% to 22% by November".
Then the feature ships, the team moves on, and nobody goes back to check. When someone does,
it is a dashboard screenshot and a gut call, and a metric that was rising anyway gets credited
to the launch.

post-launch-review reads the targets straight out of the PRD, lines them up against your
daily metrics and customer feedback, and gives the same answer every time you run it:

> **Quick Reorder hit 1 of 4 targets. Iterate.** Median checkout time hit its target. 30-day
> repeat purchase rate and reorder adoption moved partway. Orders per weekly active user
> missed, and was already rising before launch. Feedback got warmer (+39 points net).

## Quickstart

```bash
pipx install post-launch-review     # or: pip install post-launch-review   (Python 3.10+, zero dependencies)
post-launch-review --demo           # keyless demo on the bundled example
post-launch-review prd.md metrics.csv --feedback feedback.csv --out-dir review
open review/review.html
```

From source:

```bash
git clone https://github.com/yashkkapilesh/post-launch-review && cd post-launch-review
pip install -e .
post-launch-review examples/prd.md examples/metrics.csv --feedback examples/feedback.csv
# or without installing:
PYTHONPATH=src python -m post_launch_review --demo
```

## Sample output

Real output of `post-launch-review --demo` (excerpt; full run in
[examples/output/review.txt](examples/output/review.txt)):

```text
post-launch-review  prd.md + metrics.csv + feedback.csv

Quick Reorder hit 1 of 4 targets. Iterate.
Launched 2026-09-15; judged on 55 days of data after launch against 28 days
before. Median checkout time hit its target. 30-day repeat purchase rate and
reorder adoption moved partway. Orders per weekly active user missed. Feedback
got warmer (+39 points net).

  Verdict     Iterate  (score 0.50: hit 1, partial 0.5, miss 0)
  Launched    2026-09-15   charted 2026-11-15

Targets

  Metric                            Result           Now  Target           Gap
  30-day repeat purchase rate       Partial        20.3%  22% or more      58%
  Median checkout time              Hit           55.4 s  60 s or less    114%
  Reorder adoption                  Partial        17.9%  25% or more      72%
  Orders per weekly active user     Miss            1.55  1.7 or more      48%
  Guardrail: support tickets per 1… Held            5.34  below 6
  Gap: share of the distance from baseline to target covered so far

Why
  - 30-day repeat purchase rate covered 58% of the way to 22% (18% to 20.3%).
  - Median checkout time reached 55.4 s against a target of 60 s.
  - Reorder adoption covered 72% of the way to 25% (0% to 17.9%).
  - Orders per weekly active user is at 1.55, short of 1.7. It was already
    moving before launch; the old trend explains most of it.
  - Guardrail held: support tickets per 1k orders at 5.34 (limit 6).
  - Feedback is warmer after launch: net sentiment -14 before, +25 after (28 and
    36 comments).

Next
  1. Close the gap on 30-day repeat purchase rate: 20.3% now, 22% needed (1.7
     points to go).
  2. Close the gap on reorder adoption: 17.9% now, 25% needed (7.1 points to
     go).
  3. Close the gap on orders per weekly active user: 1.55 now, 1.7 needed (0.15
```

Then the next steps ("Do not credit the launch for orders per weekly active user: it was
already moving. A holdout group would settle it.") and the feedback shift. The example is a
fictional grocery app's Quick Reorder launch: [PRD](examples/prd.md),
[metrics](examples/metrics.csv), [feedback](examples/feedback.csv).

Every run can also write the [HTML report](examples/output/review.html) (no JavaScript,
light and dark), the [share card](examples/output/review.svg) at the top of this page
(1200×630, fonts embedded), [Markdown](examples/output/review.md),
[JSON](examples/output/review.json) and a badge:

```markdown
![Post-launch review: iterate · 1 of 4 targets hit](https://img.shields.io/badge/post--launch%20review-iterate%20%C2%B7%201%20of%204%20targets%20hit-orange)
```

## Input

**The PRD** (Markdown). Targets are read from sections whose heading mentions success,
metrics, goals, targets, KPIs, OKRs or guardrails. Any of these work:

```markdown
Launch date: 2026-09-15

## Success metrics
- Increase 30-day repeat purchase rate (`repeat_rate_30d`) from 18% to 22% by 2026-11-15
- Reduce median checkout time from 94 s to under 60 s by Nov 15, 2026
- Reorder adoption: 25% of weekly active users by Q4 2026
- Orders per weekly active user 1.4 -> 1.7 within 60 days of launch

## Guardrails
- Support tickets per 1k orders stay below 6

| Metric | Baseline | Target | By | Type |
|---|---|---|---|---|
| Activation | 32% | 40% | 2026-11-30 | |
```

Run `post-launch-review prd.md --targets` to see what was found. A name in backticks pins the
metrics column; otherwise the column whose name shares the most words with the target wins.

**metrics.csv**: one row per day. Wide (`date,repeat_rate_30d,checkout_seconds_median,...`)
or long (`date,metric,value`). A target written in percent against a column of fractions
(0.22) is read in percent.

**feedback.csv** (optional): `date`, `text` (or comment, feedback, review, body...) and an
optional `rating`. Comments before the launch date are "before", the rest "after".

## How scoring works

All rules and arithmetic, no model. Same files, same verdict, every run.

| Step | Rule |
|---|---|
| Windows | Before: the 28 days up to launch (`--pre-days`). After: launch + 7 settling days (`--settle-days`) to the deadline, or the last day of data. |
| Now | Mean of the last 14 days (`--window`) up to the deadline or the last day of data. |
| Hit | Now meets the target in the PRD's direction. Guardrails: held or breached. |
| Partial | Not hit, but now covered at least half (`--partial`) of the gap from the baseline (the PRD's, else the pre-launch mean). |
| Change | After mean minus before mean, Welch 95% interval (normal approximation), Cohen's d on the pooled standard deviation. |
| Trend check | A least-squares line through the before window is carried forward. If it explains at least half the change, the change is not credited to the launch. |
| Feedback | Word-list sentiment with negation; net = share positive minus share negative. A shift of 10 points or more is warmer or colder (needs 5+ comments each side). |
| Verdict | Hit 1, partial 0.5, miss 0, averaged over the targets. **Keep** at 0.75+ with no guardrail breached and feedback not colder. **Kill** at 0.25 or less when nothing moved beyond its old trend and feedback did not warm. **Iterate** otherwise. |

## CLI

```text
post-launch-review PRD.md METRICS.csv [--feedback FEEDBACK.csv] [-f text|md|json|html|svg|badge]
                   [-o FILE] [--out-dir DIR] [--name NAME] [--launch DATE] [--as-of DATE]
                   [--pre-days N] [--settle-days N] [--window N] [--partial F]
                   [--redact] [--redact-names A,B] [--no-quotes] [--fail-on iterate|kill]
                   [--summary FILE] [--targets] [--llm] [--provider auto|anthropic|openai|ollama]
                   [--model NAME] [--demo] [--no-color] [-q]
```

- `--out-dir` writes `review.html`, `.md`, `.json`, `.svg`, `.txt` and `review.badge.md`.
- Exit codes: `0` ok, `1` gate failed (`--fail-on`), `2` usage or input error.

## GitHub Action: a weekly review until the call is made

```yaml
- uses: yashkkapilesh/post-launch-review@v0.1.0   # pin to a commit SHA in production
  with:
    prd: docs/prd/quick-reorder.md
    metrics: data/quick-reorder-metrics.csv
    feedback: data/quick-reorder-feedback.csv
    fail-on: kill
```

Inputs: `prd`, `metrics`, `feedback`, `fail-on`, `launch`, `out-dir`, `redact` (default on),
`python-version`. Outputs: `verdict`, `score`. The Markdown report goes to the job summary.
Full example: [examples/github-workflow.yml](examples/github-workflow.yml).

## Use it from your AI agent

The [Agent Skill](skill/post-launch-review/SKILL.md) tells the agent to run the deterministic
CLI and then write the review: what the launch did, what the data cannot tell, what customers
said, and what to do next.

| Harness | Install |
|---|---|
| Claude Code | `cp -r skill/post-launch-review ~/.claude/skills/` |
| Codex CLI | add `skill/post-launch-review/SKILL.md` to your `AGENTS.md` (or reference it from there) |
| Cursor | add `skill/post-launch-review/SKILL.md` as a project rule (`.cursor/rules/post-launch-review.md`) |
| Gemini CLI | reference `skill/post-launch-review/SKILL.md` from your `GEMINI.md` |

Then ask: *"Did Quick Reorder work? PRD in docs/prd, metrics and feedback exports in data/."*

## Why not Amplitude / Mixpanel / Statsig / a chatbot?

Analytics tools show the charts but do not know what the PRD promised, so someone still has
to line targets up with metrics and make the call. Experimentation platforms do it properly
when you ran a controlled test; most launches ship to everyone. A chatbot will write a
confident review that changes every run and cannot be trusted with the arithmetic.
post-launch-review is the missing step in between: free, local, deterministic, reading the
PRD you already wrote and the CSV exports you already have, and honest about a metric that
was moving anyway.

## Privacy

- Runs entirely on your machine. No login, no telemetry, no network calls by default.
- The HTML report is self-contained, has no JavaScript and loads nothing remote.
- Customer quotes stay in your local report. `--redact` masks emails, phone numbers and
  handles; `--redact-names` masks listed names; `--no-quotes` leaves quotes out.
- `--llm` is opt-in. It sends **only the target results and feedback counts** (metric names,
  statuses, numbers, trend flags, comment counts, net sentiment and the deterministic reasons).
  It never sends metric rows, customer comments or the PRD text, says what it sends before it
  sends it, and cannot change the verdict. Keys come from environment variables only.

## Configuration

| Setting | How |
|---|---|
| Launch date | from the PRD (`Launch date: 2026-09-15` or front matter `launch:`), or `--launch` |
| Evaluation day | last day of data, or `--as-of` |
| Windows | `--pre-days 28`, `--settle-days 7`, `--window 14` |
| Partial threshold | `--partial 0.5` |
| Feature name | `--name "Quick Reorder"` (default: the PRD title) |
| LLM provider | `ANTHROPIC_API_KEY` (a current Sonnet model by default), or `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `--model`, or `OLLAMA_HOST` + `--model`; override the model with `POST_LAUNCH_REVIEW_MODEL` |

## Roadmap

- PostHog, Amplitude and Mixpanel export adapters (CSV first, API behind a flag)
- Holdout and staged-rollout support: compare treated and untreated groups directly
- Weekly-seasonality adjustment in the trend check
- Reading targets from `product.md` / `metrics.yaml` (the family standard)
- Review history: the same launch at 30, 60 and 90 days on one chart

## Contributing

New target phrasings, export formats and sentiment words are small, well-tested PRs. See
[CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md) and
[SECURITY.md](SECURITY.md). To record a terminal demo, run `vhs docs/demo.tape`
([vhs](https://github.com/charmbracelet/vhs)).

## Part of the PM tools family

Free, local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): grades the interviewer, not the interview: a deterministic Interviewer Score for customer-interview transcripts
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement (tensions backed by verified quotes) instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): an evidence-graded PRD: every claim tagged Evidence / Assumption / Opinion and linked to its source
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: turns a user story into a ranked edge-case matrix and Gherkin
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified? Maps a PR's diff to the spec's requirements
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): "why does this feature exist?" Traceability from quote to requirement to ticket to release
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): a forecasting score for PMs: past RICE/ICE estimates against outcomes
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance: tags each item by where it came from
- [premortem](https://github.com/yashkkapilesh/premortem): a red-team panel of five personas that attacks a proposal before you bet on it
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps: what changed, what slipped, what never moved
- [statusd](https://github.com/yashkkapilesh/statusd): cross-tool status diffs, written once for execs, engineering and sales
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decision records detected in Slack and docs, indexed and searchable
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting, from your calendar
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): a misalignment heatmap: do we actually agree on the goal?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): any doc rewritten as an exec brief, a sales FAQ and a risk view
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan against the code: missing, unplanned and renamed events
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star decomposition down to the events you actually log
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness checks in CI, go or no-go
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): **this repo**
- [screen2process](https://github.com/yashkkapilesh/screen2process): as-is processes, SOPs and BPMN from screen recordings and click logs
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run with an evidence pack
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code, with file:line traceability
- [change-impact](https://github.com/yashkkapilesh/change-impact): BRD diff and impact analysis across stories, tests and APIs
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product, as eight story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on PM work
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): a daily product-sense puzzle
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews with rubric scoring
- [product-md](https://github.com/yashkkapilesh/product-md): product.md and a Product Context MCP server, the anchor standard for this family

If post-launch-review got your team to actually close the loop on a launch, a star helps other PMs find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh

The HTML report and share card embed two fonts under the SIL Open Font License 1.1:
Schibsted Grotesk and JetBrains Mono. Their licences ship next to the font files in
[src/post_launch_review/assets/fonts/](src/post_launch_review/assets/fonts/).
