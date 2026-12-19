"""Structured audit log (JSONL) for extraction runs.

Each run appends one JSON object per line with the run id, extractor
version, latency, and outcome counts, so extraction behaviour is
observable and reproducible.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path


class AuditLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = uuid.uuid4().hex[:12]
        self._start = time.perf_counter()

    def log_run(self, extractor_version: str, counts: dict, extra: dict | None = None) -> dict:
        record = {
            "run_id": self.run_id,
            "extractor_version": extractor_version,
            "latency_ms": round((time.perf_counter() - self._start) * 1000, 2),
            "counts": counts,
        }
        if extra:
            record.update(extra)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
        return record


def read_audit_log(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
