import json

from ai.extractor import LocalExtractor
from ai.review_queue import (
    alias_map_from_feedback,
    build_review_queue,
    load_feedback,
    record_correction,
    write_review_queue,
)


def test_review_queue_routing_and_write(tmp_path):
    items = [{"snippet_id": "SNP-099", "field_name": "site_status", "value": "Active", "reason": "low_confidence", "confidence": 0.5}]
    queue = build_review_queue(items)
    assert queue[0]["status"] == "pending"
    assert queue[0]["reason"] == "low_confidence"
    path = write_review_queue(queue, tmp_path / "review_queue.json")
    assert json.loads(path.read_text())[0]["review_id"] == "REV-0001"


def test_feedback_learning_changes_behaviour(tmp_path):
    feedback_path = tmp_path / "feedback.json"
    snippet = {"snippet_id": "SNP-X", "text": "Site status update: the site is Active for protocol ONC-2024-101."}
    # Before feedback, "Active" is not a canonical status: nothing extracted.
    assert "site_status" not in LocalExtractor().extract(snippet).accepted()
    # Reviewer correction teaches the alias; later extraction uses it.
    record_correction(feedback_path, "site_status", "Active", "Activated", reviewer="qa-reviewer")
    alias_map, log = alias_map_from_feedback(load_feedback(feedback_path))
    assert alias_map["site_status"]["active"] == "Activated"
    assert any("Active" in entry for entry in log)
    result = LocalExtractor(alias_map=alias_map).extract(snippet)
    assert result.accepted()["site_status"] == "Activated"
    field = next(f for f in result.fields if f.field_name == "site_status")
    assert field.grounded is True  # grounded via the matched source phrase
