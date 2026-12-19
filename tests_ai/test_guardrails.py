from ai.guardrails import check_field, contains_phi_like, phi_findings


def test_missing_citation_rejected():
    decision, reason = check_field({"source_snippet_id": "", "grounded": True, "confidence": 0.99})
    assert decision == "reject"
    assert reason == "missing_citation"


def test_ungrounded_routed_to_review():
    decision, reason = check_field({"source_snippet_id": "SNP-001", "grounded": False, "confidence": 0.99})
    assert decision == "review"
    assert reason == "ungrounded"


def test_low_confidence_routed_to_review():
    decision, reason = check_field({"source_snippet_id": "SNP-001", "grounded": True, "confidence": 0.50})
    assert decision == "review"
    assert reason == "low_confidence"


def test_grounded_high_confidence_accepted():
    decision, _ = check_field({"source_snippet_id": "SNP-001", "grounded": True, "confidence": 0.95})
    assert decision == "accept"


def test_phi_patterns_blocked():
    assert contains_phi_like("SSN 123-45-6789 on file") is True
    assert contains_phi_like("call 555-123-4567 for details") is True
    assert contains_phi_like("contact jane.doe@example.com") is True
    assert contains_phi_like("Site is Activated effective 2025-12-15") is False
    assert "ssn_pattern" in phi_findings("SSN 123-45-6789")
