"""Evaluation harness with enforced thresholds.

Scores the extractor against a labeled dataset: per-field and overall
precision, recall, and F1, plus the grounding rate of accepted fields.
Thresholds are enforced in tests: precision >= 0.90, recall >= 0.80,
grounding rate == 1.0 for accepted fields.
"""
from __future__ import annotations

THRESHOLDS = {"precision": 0.90, "recall": 0.80, "grounding_rate": 1.0}


def _values_equal(a, b) -> bool:
    return str(a).strip().lower() == str(b).strip().lower()


def evaluate(extractor, snippets: list[dict], labeled: list[dict]) -> dict:
    by_id = {s["snippet_id"]: s for s in snippets}
    tp = fp = fn = 0
    accepted_total = 0
    accepted_grounded = 0
    per_field: dict[str, dict] = {}

    for item in labeled:
        snippet = by_id[item["snippet_id"]]
        result = extractor.extract(snippet)
        predicted = {}
        for f in result.fields:
            if f.grounded:
                predicted[f.field_name] = f.value
                accepted_total += 1
                accepted_grounded += 1
        expected = item["expected"]
        for name in set(expected) | set(predicted):
            stats = per_field.setdefault(name, {"tp": 0, "fp": 0, "fn": 0})
            if name in expected and name in predicted and _values_equal(predicted[name], expected[name]):
                tp += 1
                stats["tp"] += 1
            elif name in predicted and name not in expected:
                fp += 1
                stats["fp"] += 1
            elif name in expected and name in predicted:
                fp += 1
                fn += 1
                stats["fp"] += 1
                stats["fn"] += 1
            else:
                fn += 1
                stats["fn"] += 1

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    grounding_rate = accepted_grounded / accepted_total if accepted_total else 1.0
    for stats in per_field.values():
        p = stats["tp"] / (stats["tp"] + stats["fp"]) if (stats["tp"] + stats["fp"]) else 1.0
        r = stats["tp"] / (stats["tp"] + stats["fn"]) if (stats["tp"] + stats["fn"]) else 1.0
        stats["precision"] = round(p, 4)
        stats["recall"] = round(r, 4)

    report = {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "grounding_rate": round(grounding_rate, 4),
        "tp": tp, "fp": fp, "fn": fn,
        "per_field": per_field,
        "thresholds": THRESHOLDS,
    }
    report["passed"] = (
        precision >= THRESHOLDS["precision"]
        and recall >= THRESHOLDS["recall"]
        and grounding_rate == THRESHOLDS["grounding_rate"]
    )
    return report
