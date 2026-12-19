from ai.eval_harness import THRESHOLDS, evaluate
from ai.extractor import LocalExtractor


def test_eval_thresholds_enforced(snippets, labeled):
    report = evaluate(LocalExtractor(), snippets, labeled)
    assert report["precision"] >= THRESHOLDS["precision"], report
    assert report["recall"] >= THRESHOLDS["recall"], report
    assert report["grounding_rate"] == 1.0, report
    assert report["passed"] is True


def test_eval_reports_per_field(snippets, labeled):
    report = evaluate(LocalExtractor(), snippets, labeled)
    for name in ("site_status", "activation_date", "visit_window_days", "document_type"):
        assert name in report["per_field"]
        assert report["per_field"][name]["tp"] > 0
