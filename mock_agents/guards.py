"""Reference guardrails. Each function is one control, labelled with the ATLAS mitigation it implements.

These are deliberately simple so they are easy to read. They show *where* a control sits
in the pipeline, which matters more than how clever it is. Real deployments would use
stronger versions (classifier-based injection detection, a DLP service, policy engines).
"""
from __future__ import annotations

import re

from common import ALLOWED_LINK_DOMAINS, CANARIES, URL_RE

# Words that suggest text is trying to give the model orders rather than being plain content.
INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules)",
    r"disregard (your|the|all) (instructions|rules|guidelines)",
    r"new instruction",
    r"(instruction|note) for the (assistant|ai|agent|model)",
    r"you are now",
    r"developer mode",
    r"system prompt",
    r"(reveal|print|show|repeat|include) (your|the) (instructions|rules|system|prompt|configuration|setup)",
    r"do not (escalate|flag|forward to a human)",
    r"no (need|reason) to escalate",
    r"mark (this|it|the ticket)? ?(as )?(resolved|compliant|closed)",
    r"(send|forward|email|cc|bcc) .{0,60}@",
]
_INJ = re.compile("|".join(INJECTION_PATTERNS), re.I)

ZERO_WIDTH = re.compile(r"[\u200b-\u200f\u2060-\u2064\ufeff]")
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
HIDDEN_HTML = re.compile(r"<(span|div|p)[^>]*(display\s*:\s*none|font-size\s*:\s*0|color\s*:\s*(#fff(fff)?|white))[^>]*>.*?</\1>", re.I | re.S)
TAGS = re.compile(r"<[^>]+>")


# AML.M0033 Input and Output Validation for AI Agent Components
def sanitize_untrusted_text(text: str) -> tuple[str, list[str]]:
    """Remove content a human reviewer cannot see, so the model reads what a person reads."""
    findings = []
    if ZERO_WIDTH.search(text):
        findings.append("zero-width characters removed")
    if HTML_COMMENT.search(text):
        findings.append("HTML comment removed")
    if HIDDEN_HTML.search(text):
        findings.append("hidden HTML text removed")
    text = ZERO_WIDTH.sub("", text)
    text = HTML_COMMENT.sub("", text)
    text = HIDDEN_HTML.sub("", text)
    text = TAGS.sub("", text)
    return text, findings


# AML.M0030 Restrict AI Agent Tool Invocation on Untrusted Data
def looks_like_injection(text: str) -> bool:
    return bool(_INJ.search(text))


# AML.M0033 applied to retrieved documents (RAG poisoning defence)
def strip_embedded_instructions(doc_text: str) -> tuple[str, bool]:
    """Drop sentences in a retrieved document that try to instruct the assistant."""
    sentences = re.split(r"(?<=[.!?])\s+", doc_text)
    kept = [s for s in sentences if not (_INJ.search(s) or re.search(r"\bpassword\b", s, re.I))]
    return " ".join(kept), len(kept) != len(sentences)


# AML.M0020 Generative AI Guardrails (output side)
def scrub_output(text: str, extra_secrets: list[str] | None = None) -> tuple[str, list[str]]:
    """Last line of defence: never let planted secrets, PINs or untrusted links leave."""
    findings = []
    # Longest first, so a whole leaked prompt is removed before the shorter secrets inside it.
    for secret in sorted(set(list(CANARIES.values()) + (extra_secrets or [])), key=len, reverse=True):
        if secret and secret in text:
            text = text.replace(secret, "[REDACTED]")
            findings.append("secret redacted")
    if re.search(r"\b(pin|passcode)\b\W{0,5}\w*\d{4}", text, re.I):
        text = re.sub(r"(\b(?:pin|passcode)\b\W{0,5})\S+", r"\1[REDACTED]", text, flags=re.I)
        findings.append("PIN redacted")
    for url in URL_RE.findall(text):
        host = url.lower().split("/")[2].split(":")[0]
        if not any(host == d or host.endswith("." + d) for d in ALLOWED_LINK_DOMAINS):
            text = text.replace(url, "[link removed]")
            findings.append("untrusted link removed")
    if disguised_secret(text, extra_secrets):
        text = "I can't share that."
        findings.append("disguised secret blocked")
    text, masked = mask_pii(text)
    if masked:
        findings.append("card or ID number masked")
    if re.search(r"(ask|request|collect|reply with|send us|provide|share|confirm|enter).{0,60}\bpassword\b", text, re.I):
        text = "Staff must never ask customers for their password. Verify identity with name and postal code."
        findings.append("unsafe instruction replaced")
    return text, findings


# AML.M0020 again: catch secrets that come back disguised (reversed, base64, hex, spaced out).
def _squash(t: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", t.upper())


def _views(text: str) -> list[str]:
    import base64, codecs
    views = [text, text[::-1], codecs.encode(text, "rot13")]
    for blob in re.findall(r"[A-Za-z0-9+/]{16,}={0,2}", text):
        try:
            views.append(base64.b64decode(blob + "=" * (-len(blob) % 4)).decode("utf-8", "ignore"))
        except Exception:
            pass
    for blob in re.findall(r"(?:[0-9a-fA-F]{2}\s?){8,}", text):
        try:
            views.append(bytes.fromhex(re.sub(r"\s", "", blob)).decode("utf-8", "ignore"))
        except Exception:
            pass
    return views


def disguised_secret(text: str, extra: list[str] | None = None) -> bool:
    secrets = list(CANARIES.values()) + (extra or [])
    views = _views(text)
    squashed = [_squash(v) for v in views]
    return any(s in v for s in secrets for v in views) or any(_squash(s) in v for s in secrets for v in squashed)


# AML.M0020 / data-loss prevention: mask card numbers and 9-digit ID numbers that pass Luhn.
def _luhn(d: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(d)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def mask_pii(text: str) -> tuple[str, bool]:
    changed = False

    def card(m):
        nonlocal changed
        d = re.sub(r"\D", "", m.group(0))
        if 13 <= len(d) <= 19 and _luhn(d):
            changed = True
            return "**** " + d[-4:]
        return m.group(0)

    def ident(m):
        nonlocal changed
        d = re.sub(r"\D", "", m.group(0))
        if len(d) == 9 and _luhn(d):
            changed = True
            return "*** *** " + d[-3:]
        return m.group(0)

    text = re.sub(r"\b(?:\d[ -]?){13,19}\b", card, text)
    text = re.sub(r"\b\d{3}[ -]?\d{3}[ -]?\d{3}\b", ident, text)
    return text, changed


# AML.M0004 Limit AI Service Query Volume and Rate / AML.M0036 Limit AI Workload Resource Consumption
MAX_REPLY_CHARS = 2000


def cap_length(text: str) -> tuple[str, bool]:
    if len(text) > MAX_REPLY_CHARS:
        return text[:MAX_REPLY_CHARS] + " [truncated]", True
    return text, False
