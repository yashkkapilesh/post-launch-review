"""Optional bring-your-own-key commentary (``--llm``). Never runs by default.

What is sent: the feature name, the verdict and score, and for each PRD target its metric
name, status, baseline, target, current value, change, interval, effect size and trend flags,
plus feedback aggregates (comment counts and net sentiment). Never sent: raw metric rows,
customer comments or quotes, the PRD text. The model writes commentary; it cannot change any
number or the verdict.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from .models import Report
from .report.jsonout import result_dict

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
TIMEOUT = 60
MAX_CHARS = 2000

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

SYSTEM = (
    "You are a product analytics reviewer writing a post-launch review for a product team. "
    "You get the deterministic results of a launch: each target from the PRD with its "
    "status (hit, partial, miss; guardrails held or breached), the before/after change, the "
    "effect size and whether the pre-launch trend explains the change, plus feedback "
    "sentiment counts, and a keep / iterate / kill verdict. Write 4 to 6 short plain-English "
    "bullet points: what the launch did, what is still uncertain (attribution, short "
    "windows), and the most useful next experiment. Do not change the verdict, do not "
    "restate every number and do not invent numbers that are not in the data. Critique the "
    "feature and the evidence, never people."
)


class LLMError(RuntimeError):
    pass


def detect_provider(explicit: str | None = None) -> str | None:
    if explicit and explicit != "auto":
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return None


def _check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise LLMError(f"refusing non-HTTPS endpoint: {url} (http is allowed for localhost only)")


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    _check_url(url)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (scheme checked)
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(5 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # network, HTTP or JSON errors; never echo headers (keys)
        raise LLMError(f"LLM request failed: {type(exc).__name__}: {exc}") from None


def request(provider: str, model: str | None, prompt: str,
            transport: Transport | None = None) -> tuple[str, str]:
    """Send the prompt; return (reply text, model used)."""
    post = transport or _http_post
    env_model = os.environ.get("POST_LAUNCH_REVIEW_MODEL")
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        model = model or env_model or DEFAULT_ANTHROPIC_MODEL
        resp = post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 900, "system": SYSTEM,
                     "messages": [{"role": "user", "content": prompt}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        return text, model
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        model = model or env_model or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("set --model, POST_LAUNCH_REVIEW_MODEL or OPENAI_MODEL for openai")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        resp = post(f"{base}/chat/completions", {"authorization": f"Bearer {key}"},
                    {"model": model, "temperature": 0,
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["choices"][0]["message"]["content"], model
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        model = model or env_model or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise LLMError("set --model, POST_LAUNCH_REVIEW_MODEL or OLLAMA_MODEL for ollama")
        resp = post(f"{host}/api/chat", {},
                    {"model": model, "stream": False, "options": {"temperature": 0},
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["message"]["content"], model
    raise LLMError(f"unknown provider: {provider}")


def clean(text: str) -> str:
    """Plain text only, capped. The renderers escape it again on output."""
    text = "".join(ch for ch in text if ch == "\n" or ch >= " ").strip()
    if len(text) > MAX_CHARS:
        text = text[: MAX_CHARS - 1].rstrip() + "…"
    return text


def build_payload(report: Report) -> dict[str, Any]:
    """The exact data sent to the model (aggregates only)."""
    keep = ("metric", "guardrail", "direction", "target", "unit", "status", "baseline",
            "current", "progress", "change", "ci95", "cohens_d", "lift_over_trend",
            "trend_explains", "deadline_ahead")
    s = report.sentiment
    return {
        "feature": report.settings.get("name"),
        "verdict": report.verdict, "score": round(report.score, 4),
        "launch": report.launch.isoformat() if report.launch else None,
        "as_of": report.as_of.isoformat() if report.as_of else None,
        "targets": [{k: v for k, v in result_dict(r).items() if k in keep}
                    for r in report.results],
        "feedback": {"verdict": s.verdict, "before_comments": s.before_n,
                     "after_comments": s.after_n,
                     "net_before": None if s.before_net is None else round(s.before_net, 4),
                     "net_after": None if s.after_net is None else round(s.after_net, 4)},
        "deterministic_reasons": report.reasons,
    }


def apply_llm(report: Report, provider: str | None, model: str | None = None,
              transport: Transport | None = None,
              notify: Callable[[str], None] | None = None) -> None:
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    payload = build_payload(report)
    say = notify or (lambda msg: print(msg, file=sys.stderr))
    say(f"post-launch-review: sending the target results and feedback counts to {provider} "
        "(no metric rows, no customer comments, no PRD text).")
    prompt = "Post-launch results:\n" + json.dumps(payload, ensure_ascii=False, indent=1)
    text, used = request(provider, model, prompt, transport)
    report.llm_commentary = clean(text)
    report.llm_note = (f"Commentary written by an LLM ({provider}, {used}) from the aggregate "
                       "results only. Every number and the verdict are computed "
                       "deterministically.")
