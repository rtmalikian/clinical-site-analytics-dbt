"""Guardrails for grounded extraction.

Rules enforced before any extracted field is accepted:
1. Citation required: a field without a source snippet id is rejected.
2. PHI-like pattern block: snippets containing SSN or phone patterns are
   blocked from extraction and routed to human review (synthetic data only;
   this is a safety net, not a de-identification system).
3. Confidence routing: fields below the confidence threshold go to the
   human review queue instead of being accepted.
4. Grounding: accepted fields must validate against the cited source text.
"""
from __future__ import annotations

import re

CONFIDENCE_THRESHOLD = 0.80

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PHONE_RE = re.compile(r"(\b\d{3}[-. ]\d{3}[-. ]\d{4}\b|\(\d{3}\)\s*\d{3}-\d{4})")
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")


def contains_phi_like(text: str) -> bool:
    """Return True if text matches SSN, phone, or email patterns."""
    return bool(_SSN_RE.search(text) or _PHONE_RE.search(text) or _EMAIL_RE.search(text))


def phi_findings(text: str) -> list[str]:
    findings = []
    if _SSN_RE.search(text):
        findings.append("ssn_pattern")
    if _PHONE_RE.search(text):
        findings.append("phone_pattern")
    if _EMAIL_RE.search(text):
        findings.append("email_pattern")
    return findings


def check_field(field: dict) -> tuple[str, str]:
    """Classify an extracted field: ('accept'|'review'|'reject', reason)."""
    if not field.get("source_snippet_id"):
        return "reject", "missing_citation"
    if not field.get("grounded"):
        return "review", "ungrounded"
    if float(field.get("confidence", 0.0)) < CONFIDENCE_THRESHOLD:
        return "review", "low_confidence"
    return "accept", "ok"
