from ai.extractor import LocalExtractor, validate_grounding


def test_extracts_grounded_activation_fields(snippets):
    snippet = next(s for s in snippets if s["snippet_id"] == "SNP-001")
    result = LocalExtractor().extract(snippet)
    accepted = result.accepted()
    assert accepted["site_status"] == "Activated"
    assert accepted["activation_date"] == "2025-12-15"
    assert accepted["document_type"] == "Site Activation Letter"
    for f in result.fields:
        assert f.source_snippet_id == "SNP-001"
        assert f.grounded is True


def test_extracts_visit_window(snippets):
    snippet = next(s for s in snippets if s["snippet_id"] == "SNP-005")
    accepted = LocalExtractor().extract(snippet).accepted()
    assert accepted["visit_window_days"] == 4


def test_grounding_rejects_value_not_in_source():
    assert validate_grounding("activation_date", "2030-01-01", "Activated effective 2025-12-15") is False
    assert validate_grounding("site_status", "Suspended", "The site is Activated") is False
    assert validate_grounding("visit_window_days", 9, "the visit window is 4 days") is False


def test_grounding_accepts_normalized_match():
    assert validate_grounding("site_status", "Activated", "site is ACTIVATED today", "Activated") is True
    assert validate_grounding("activation_date", "2025-12-15", "effective 15 December 2025") is True


def test_every_accepted_field_is_grounded(snippets):
    extractor = LocalExtractor()
    for snippet in snippets:
        for f in extractor.extract(snippet).fields:
            if f.grounded:
                assert validate_grounding(f.field_name, f.value, snippet["text"], f.matched_text)
