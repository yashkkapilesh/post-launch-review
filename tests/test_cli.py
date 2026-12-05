import json

from post_launch_review.cli import main
from post_launch_review.llm import LLMError, apply_llm, build_payload, request

from helpers import EXAMPLES, example_report

ARGS = [str(EXAMPLES / "prd.md"), str(EXAMPLES / "metrics.csv"), "--feedback",
        str(EXAMPLES / "feedback.csv")]


def test_demo_runs(capsys):
    assert main(["--demo", "--no-color"]) == 0
    assert "Quick Reorder hit 1 of 4 targets" in capsys.readouterr().out


def test_out_dir(tmp_path):
    assert main([*ARGS, "-q", "--out-dir", str(tmp_path)]) == 0
    for ext in ("html", "md", "json", "svg", "txt", "badge.md"):
        assert (tmp_path / f"review.{ext}").exists()


def test_fail_on(capsys):
    assert main([*ARGS, "-q", "--fail-on", "iterate"]) == 1
    assert main([*ARGS, "-q", "--fail-on", "kill"]) == 0


def test_missing_file(capsys):
    assert main(["nope.md", "nope.csv"]) == 2
    assert "error" in capsys.readouterr().err


def test_usage_error(capsys):
    assert main([]) == 2


def test_bad_launch_arg(capsys):
    assert main([*ARGS, "--launch", "someday"]) == 2


def test_targets_listing(capsys):
    assert main([str(EXAMPLES / "prd.md"), "--targets"]) == 0
    assert "guardrail" in capsys.readouterr().out


def test_redact_names(tmp_path):
    out = tmp_path / "r.json"
    assert main([*ARGS, "-f", "json", "-o", str(out), "--redact"]) == 0
    text = out.read_text()
    assert "@example.com" not in json.dumps(json.loads(text)["feedback"]["complaints"])


def test_summary_append(tmp_path):
    s = tmp_path / "sum.md"
    assert main([*ARGS, "-q", "--summary", str(s)]) == 0
    assert "Verdict: iterate" in s.read_text()


def test_llm_needs_key(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    try:
        apply_llm(example_report(), None)
    except LLMError:
        return
    raise AssertionError("expected LLMError")


def test_llm_payload_has_no_comments():
    p = json.dumps(build_payload(example_report()))
    assert "duplicate bananas" not in p and "iterate" in p


def test_llm_with_fake_transport(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    seen = {}

    def fake(url, headers, body):
        seen["url"] = url
        return {"content": [{"type": "text", "text": "- Fix duplicates first."}]}

    r = example_report()
    apply_llm(r, "anthropic", transport=fake, notify=lambda m: None)
    assert seen["url"].startswith("https://") and "duplicates" in r.llm_commentary


def test_llm_refuses_plain_http(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://example.com/v1")
    try:
        request("openai", "m", "hi")
    except LLMError as exc:
        assert "non-HTTPS" in str(exc)
