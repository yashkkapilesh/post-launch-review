"""``--redact``: mask emails, phone numbers and a list of names in feedback quotes."""

from __future__ import annotations

import re

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s().\-]{7,}\d(?!\w)")
HANDLE_RE = re.compile(r"(?<![\w@])@[A-Za-z0-9_]{2,30}\b")


def redact(text: str, names: list[str] | None = None) -> str:
    out = EMAIL_RE.sub("[email]", text)
    out = PHONE_RE.sub("[phone]", out)
    out = HANDLE_RE.sub("[handle]", out)
    for name in sorted({n.strip() for n in names or [] if len(n.strip()) > 1}, key=len,
                       reverse=True):
        out = re.sub(rf"(?i)\b{re.escape(name)}\b", "[name]", out)
    return out


def parse_names(value: str) -> list[str]:
    return [n for n in (p.strip() for p in value.split(",")) if n]
