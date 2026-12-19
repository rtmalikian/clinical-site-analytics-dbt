"""Human-in-the-loop review queue and feedback learning.

Fields that are ungrounded, low-confidence, or blocked by guardrails are
written to a review queue (JSON) for a human reviewer. Reviewer
corrections are stored in a feedback file; applying feedback builds an
alias map that changes later extraction behaviour (e.g. the phrase
"Active" learned as the canonical status "Activated"), and every learned
alias is logged so the change is auditable.
"""
from __future__ import annotations

import json
from pathlib import Path


def build_review_queue(items: list[dict]) -> list[dict]:
    """items: dicts with snippet_id, field_name, value, reason, confidence."""
    queue = []
    for i, item in enumerate(items, start=1):
        queue.append({
            "review_id": f"REV-{i:04d}",
            "snippet_id": item["snippet_id"],
            "field_name": item["field_name"],
            "proposed_value": item.get("value"),
            "reason": item["reason"],
            "confidence": item.get("confidence"),
            "status": "pending",
        })
    return queue


def write_review_queue(queue: list[dict], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(queue, indent=2) + "\n", encoding="utf-8")
    return path


def load_feedback(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        return {"corrections": []}
    return json.loads(path.read_text(encoding="utf-8"))


def record_correction(path: str | Path, field_name: str, raw_phrase: str, corrected_value: str, reviewer: str = "reviewer") -> dict:
    feedback = load_feedback(path)
    entry = {
        "field_name": field_name,
        "raw_phrase": raw_phrase,
        "corrected_value": corrected_value,
        "reviewer": reviewer,
    }
    feedback["corrections"].append(entry)
    Path(path).write_text(json.dumps(feedback, indent=2) + "\n", encoding="utf-8")
    return entry


def alias_map_from_feedback(feedback: dict) -> tuple[dict, list[str]]:
    """Build {field: {raw_lower: canonical}} plus an audit log of learnings."""
    alias_map: dict = {}
    log: list[str] = []
    for c in feedback.get("corrections", []):
        alias_map.setdefault(c["field_name"], {})[c["raw_phrase"].lower()] = c["corrected_value"]
        log.append(
            f"learned alias: {c['field_name']} '{c['raw_phrase']}' -> '{c['corrected_value']}' (reviewer: {c.get('reviewer', 'unknown')})"
        )
    return alias_map, log
