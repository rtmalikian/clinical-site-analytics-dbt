from ai.retrieval import TfidfIndex


def test_retrieval_returns_cited_results(snippets):
    index = TfidfIndex(snippets)
    results = index.search("visit window days scheduled date", top_k=3)
    assert results
    assert results[0].snippet_id in {"SNP-005", "SNP-010", "SNP-012", "SNP-014"}
    for r in results:
        assert r.citation  # exact source text carried as citation
        assert r.score > 0


def test_retrieval_activation_query(snippets):
    index = TfidfIndex(snippets)
    results = index.search("Site Activation Letter Activated effective", top_k=5)
    assert len(results) == 5
    # All top hits are activation letters (shorter letters rank above the
    # longer SNP-001, which is expected TF-IDF length-normalization behavior).
    for r in results:
        assert "Site Activation Letter" in r.citation
    specific = index.search("Northgate Clinical Research Center activation", top_k=3)
    assert specific[0].snippet_id == "SNP-001"
