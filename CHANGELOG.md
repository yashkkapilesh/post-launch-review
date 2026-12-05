# Changelog

## Unreleased

- Match CodeQL language selection to the Python source in this repository.

- Improve report navigation, keyboard focus, mobile controls, and print behavior while retaining the tool-specific visual system.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-05

### Added

- `post-launch-review` CLI: reads the success metrics and guardrails from a Markdown PRD
  (bullets like "Increase X from 18% to 22% by 2026-11-15", "Guardrail: Y stays below 6", or a
  table), the launch date, a daily metrics CSV (wide or long) and an optional feedback CSV.
- Per target: hit / partial / miss (guardrails held / breached), progress across the gap,
  before/after change with a Welch 95% interval, Cohen's d, and a trend check that carries the
  pre-launch trend forward so a metric that was already moving is not credited to the launch.
- Feedback: lexicon sentiment with negation, net sentiment before and after, rising words,
  praise and complaint quotes with `--redact`, `--redact-names` and `--no-quotes`.
- A keep / iterate / kill verdict with reasons and next steps, all deterministic.
- Outputs: terminal, Markdown, JSON, self-contained HTML report (light and dark, no
  JavaScript), 1200×630 SVG share card with the clipboard chart and triage tag, badge.
- `--fail-on iterate|kill` CI gate, `--summary`, a composite GitHub Action, `--targets` to
  check what the parser found in a PRD.
- Optional BYOK LLM commentary (`--llm`) that sends aggregate results only.
- Agent Skill in `skill/post-launch-review/SKILL.md`.
