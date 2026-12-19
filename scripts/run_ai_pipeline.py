"""End-to-end AI pipeline: retrieve -> extract -> guardrails -> review -> audit.

Usage:
    python scripts/run_ai_pipeline.py            # run extraction + eval
    python scripts/run_ai_pipeline.py --eval     # eval report only

Outputs (ai/output/):
    extractions.json   accepted grounded fields with citations
    review_queue.json  fields routed to human review
    audit.jsonl        structured run log
    eval_report.json   eval metrics vs thresholds
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai.audit import AuditLog
from ai.eval_harness import evaluate
from ai.extractor import EXTRACTOR_VERSION, LocalExtractor
from ai.guardrails import check_field, contains_phi_like
from ai.retrieval import TfidfIndex
from ai.review_queue import alias_map_from_feedback, build_review_queue, load_feedback, write_review_queue


def load_json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--eval", action="store_true", help="print eval report only")
    args = parser.parse_args()

    snippets = load_json("ai/data/source_snippets.json")
    labeled = load_json("ai/data/labeled_dataset.json")
    feedback = load_feedback(ROOT / "ai/data/feedback.json")
    alias_map, learn_log = alias_map_from_feedback(feedback)
    extractor = LocalExtractor(alias_map=alias_map)

    report = evaluate(extractor, snippets, labeled)
    if args.eval:
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1

    index = TfidfIndex(snippets)
    demo = index.search("site activation letter effective date", top_k=3)

    audit = AuditLog(ROOT / "ai/output/audit.jsonl")
    accepted, review_items = [], []
    counts = {"snippets": len(snippets), "accepted": 0, "review": 0, "rejected": 0, "phi_blocked": 0}

    for snippet in snippets:
        if contains_phi_like(snippet["text"]):
            counts["phi_blocked"] += 1
            review_items.append({"snippet_id": snippet["snippet_id"], "field_name": "*", "value": None, "reason": "phi_blocked", "confidence": None})
            continue
        result = extractor.extract(snippet)
        for f in result.fields:
            decision, reason = check_field(f.to_dict())
            if decision == "accept":
                accepted.append({"snippet_id": snippet["snippet_id"], **f.to_dict()})
                counts["accepted"] += 1
            elif decision == "review":
                review_items.append({"snippet_id": snippet["snippet_id"], "field_name": f.field_name, "value": f.value, "reason": reason, "confidence": f.confidence})
                counts["review"] += 1
            else:
                counts["rejected"] += 1

    out = ROOT / "ai/output"
    out.mkdir(parents=True, exist_ok=True)
    (out / "extractions.json").write_text(json.dumps(accepted, indent=2) + "\n", encoding="utf-8")
    write_review_queue(build_review_queue(review_items), out / "review_queue.json")
    (out / "eval_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    audit.log_run(EXTRACTOR_VERSION, counts, {"eval_passed": report["passed"], "learned_aliases": learn_log})

    print(f"Retrieval demo top hit: {demo[0].snippet_id} (score {demo[0].score:.4f})" if demo else "Retrieval demo: no hits")
    print(f"Accepted: {counts['accepted']}  Review: {counts['review']}  Rejected: {counts['rejected']}  PHI-blocked: {counts['phi_blocked']}")
    print(f"Eval: precision={report['precision']} recall={report['recall']} f1={report['f1']} grounding={report['grounding_rate']} passed={report['passed']}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
