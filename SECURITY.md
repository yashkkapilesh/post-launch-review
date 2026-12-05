# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1   | No        |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub private vulnerability reporting:
**Security → Report a vulnerability** on https://github.com/yashkkapilesh/post-launch-review.

- Acknowledgement within **3 business days**.
- Triage and severity assessment within **7 days**.
- Fix or mitigation for high/critical issues targeted within **30 days**, followed by a
  coordinated disclosure and a CHANGELOG entry crediting the reporter (if desired).

## Scope

In scope: the `post-launch-review` CLI and library (`src/post_launch_review`), the generated
HTML/SVG/Markdown/JSON reports, the composite GitHub Action (`action.yml`) and the Agent Skill.

Out of scope: third-party LLM providers, GitHub-hosted runners, and the content of files you
choose to process.

## Threat model (local-first)

- **Inputs are untrusted.** The PRD is read as plain text with regular expressions; CSVs with
  the standard `csv` module. No `eval`/`exec`, no `pickle`, no YAML loader, no shell, no
  formula evaluation. PRDs are capped at 2 MiB, CSVs at 10 MiB and 100,000 rows, cells at
  4,000 characters; unreadable rows become notes rather than crashes.
- **Reports are XSS-safe.** Every value from an input file is HTML-escaped in the HTML report
  and SVG card, and has `<` and `|` escaped in Markdown. The HTML report has no JavaScript and
  ships a strict Content-Security-Policy (`default-src 'none'; style-src 'unsafe-inline';
  img-src data:; font-src data:`). There is no web server.
- **Customer text.** Feedback quotes appear only in your local report. `--redact` masks emails,
  phone numbers and handles, `--redact-names` masks listed names, `--no-quotes` drops quotes.
- **No network by default.** The only network code is the optional `--llm` commentary. It
  sends target results and feedback counts only (never metric rows, comments or the PRD
  text), requires HTTPS (plain HTTP only for `localhost`, e.g. Ollama) and has a 60-second
  timeout. API keys are read from environment variables and never written anywhere.
- **GitHub Action.** Inputs reach the shell through environment variables (never interpolated
  into scripts), globbing is disabled, and the action installs from its own checkout.
  Third-party actions are pinned by commit SHA.
