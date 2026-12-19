from ai.audit import AuditLog, read_audit_log


def test_audit_log_records_run(tmp_path):
    path = tmp_path / "audit.jsonl"
    audit = AuditLog(path)
    record = audit.log_run("local-extractor-v1", {"accepted": 3, "review": 1})
    assert record["run_id"] == audit.run_id
    assert record["extractor_version"] == "local-extractor-v1"
    assert "latency_ms" in record
    rows = read_audit_log(path)
    assert len(rows) == 1
    assert rows[0]["counts"]["accepted"] == 3
