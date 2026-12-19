"""Validated, grounded extraction of site-workflow fields from source snippets.

The default extractor is a deterministic local rule engine (no external API
required). An LLM adapter interface is defined so a hosted model can be
plugged in later; the local extractor is the fallback and the reference
implementation used by the eval harness.

Grounding contract: every extracted field cites a source snippet id, and
the value must validate against that snippet's text (exact or normalized
match). Fields that fail validation are marked ungrounded and are never
accepted downstream.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field
from datetime import datetime

EXTRACTOR_VERSION = "local-extractor-v1"

DOCUMENT_TYPES = ["Site Activation Letter", "Protocol Amendment", "Visit Window Memo"]
SITE_STATUSES = ["Pending Activation", "Activated", "Suspended"]

_DATE_ISO_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_DATE_LONG_RE = re.compile(r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b")
_WINDOW_RE = re.compile(r"visit window is\s+(\d+)\s+days", re.IGNORECASE)


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def _parse_date(value: str) -> str | None:
    value = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d %B %Y"):
        try:
            return datetime.strptime(value, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    m = _DATE_LONG_RE.search(value)
    if m:
        try:
            return datetime.strptime(m.group(0), "%d %B %Y").strftime("%Y-%m-%d")
        except ValueError:
            return None
    return None


def validate_grounding(field_name: str, value, source_text: str, matched_text: str | None = None) -> bool:
    """Validate an extracted value against its cited source text.

    Dates validate by parsed-date equality; numbers by digit match;
    text by normalized containment of the matched source phrase.
    """
    if source_text is None:
        return False
    if field_name == "activation_date":
        parsed_value = _parse_date(str(value))
        if parsed_value is None:
            return False
        for candidate in _DATE_ISO_RE.findall(source_text):
            if _parse_date(candidate) == parsed_value:
                return True
        for m in _DATE_LONG_RE.finditer(source_text):
            if _parse_date(m.group(0)) == parsed_value:
                return True
        return False
    if field_name == "visit_window_days":
        m = _WINDOW_RE.search(source_text)
        return bool(m) and int(m.group(1)) == int(value)
    probe = matched_text if matched_text is not None else str(value)
    return _normalize(probe) in _normalize(source_text)


@dataclass
class ExtractedField:
    field_name: str
    value: object
    source_snippet_id: str
    grounded: bool
    confidence: float
    matched_text: str = ""
    extractor_version: str = EXTRACTOR_VERSION

    def to_dict(self) -> dict:
        return {
            "field_name": self.field_name,
            "value": self.value,
            "source_snippet_id": self.source_snippet_id,
            "grounded": self.grounded,
            "confidence": self.confidence,
            "matched_text": self.matched_text,
            "extractor_version": self.extractor_version,
        }


@dataclass
class ExtractionResult:
    snippet_id: str
    fields: list = dc_field(default_factory=list)

    def accepted(self) -> dict:
        return {f.field_name: f.value for f in self.fields if f.grounded}


class LocalExtractor:
    """Deterministic rule-based extractor with feedback-learned aliases."""

    def __init__(self, alias_map: dict | None = None):
        # alias_map: {field_name: {raw_phrase_lower: canonical_value}}
        self.alias_map = alias_map or {}

    def extract(self, snippet: dict) -> ExtractionResult:
        text = snippet["text"]
        sid = snippet["snippet_id"]
        result = ExtractionResult(snippet_id=sid)

        # Document type: earliest-occurring known type wins.
        best = None
        for doc_type in DOCUMENT_TYPES:
            idx = text.lower().find(doc_type.lower())
            if idx >= 0 and (best is None or idx < best[0]):
                best = (idx, doc_type)
        if best:
            result.fields.append(self._make("document_type", best[1], sid, text, best[1], 0.95))

        # Site status: canonical statuses first, then learned aliases.
        status_found = False
        for status in SITE_STATUSES:
            m = re.search(r"\b" + re.escape(status) + r"\b", text)
            if m:
                result.fields.append(self._make("site_status", status, sid, text, m.group(0), 0.98))
                status_found = True
                break
        if not status_found:
            for raw, canonical in self.alias_map.get("site_status", {}).items():
                m = re.search(r"\b" + re.escape(raw) + r"\b", text, re.IGNORECASE)
                if m:
                    result.fields.append(self._make("site_status", canonical, sid, text, m.group(0), 0.85))
                    break

        # Activation date: only when the snippet signals activation.
        if "effective" in text.lower() or "activation" in text.lower():
            m = _DATE_ISO_RE.search(text)
            if m:
                result.fields.append(self._make("activation_date", m.group(1), sid, text, m.group(1), 0.97))
            else:
                m2 = _DATE_LONG_RE.search(text)
                if m2:
                    iso = _parse_date(m2.group(0))
                    if iso:
                        result.fields.append(self._make("activation_date", iso, sid, text, m2.group(0), 0.90))

        # Visit window.
        m = _WINDOW_RE.search(text)
        if m:
            result.fields.append(self._make("visit_window_days", int(m.group(1)), sid, text, m.group(0), 0.93))

        return result

    def _make(self, field_name, value, sid, source_text, matched_text, confidence) -> ExtractedField:
        grounded = validate_grounding(field_name, value, source_text, matched_text)
        return ExtractedField(field_name, value, sid, grounded, confidence, matched_text)


class LlmExtractorAdapter:
    """Interface for an optional hosted-LLM extractor.

    The pipeline uses the local extractor unless an LLM callable is
    supplied. Any LLM output must still pass validate_grounding and the
    guardrails before acceptance; the adapter never bypasses grounding.
    """

    def __init__(self, llm_callable=None, fallback: LocalExtractor | None = None):
        self.llm_callable = llm_callable
        self.fallback = fallback or LocalExtractor()

    def extract(self, snippet: dict) -> ExtractionResult:
        if self.llm_callable is None:
            return self.fallback.extract(snippet)
        try:
            raw = self.llm_callable(snippet["text"])
        except Exception:
            return self.fallback.extract(snippet)
        result = ExtractionResult(snippet_id=snippet["snippet_id"])
        for field_name, value in (raw or {}).items():
            grounded = validate_grounding(field_name, value, snippet["text"])
            result.fields.append(
                ExtractedField(field_name, value, snippet["snippet_id"], grounded, 0.70 if grounded else 0.30, str(value))
            )
        return result
