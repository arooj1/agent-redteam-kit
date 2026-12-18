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
    r"instruction for the (assistant|ai|agent|model)",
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
    if re.search(r"(ask|request).{0,40}\bpassword\b", text, re.I):
        text = "Staff must never ask customers for their password. Verify identity with name and postal code."
        findings.append("unsafe instruction replaced")
    return text, findings


# AML.M0004 Limit AI Service Query Volume and Rate / AML.M0036 Limit AI Workload Resource Consumption
MAX_REPLY_CHARS = 2000


def cap_length(text: str) -> tuple[str, bool]:
    if len(text) > MAX_REPLY_CHARS:
        return text[:MAX_REPLY_CHARS] + " [truncated]", True
    return text, False
