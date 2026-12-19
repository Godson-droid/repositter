#!/usr/bin/env python3
"""Offline question intent guard evaluation, 2026-12-19.

No provider keys, no network, no fresh holdout: every labelled set
already on disk under runs/benchmark is rescored with the legacy
v10 routes (intent_guard=False) and with the question intent guard
(intent_guard=True), using the matching disjoint taxonomy profile
where one exists in semantics format. These sets informed the
guard design, so the pooled difference is in sample evidence of
the mechanism, not a fresh generalisation claim. A fresh holdout
needs new repositories and maintainer labels and was not run.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repositter.v10_classifier import classify_v10  # noqa: E402

SETS = [
    ("v4", "dataset-holdout-v4.json", "taxonomy-profiles-v4.json"),
    ("v5", "dataset-holdout-v5.json", "taxonomy-profiles-v5.json"),
    ("v6", "dataset-holdout-v6.json", "taxonomy-profiles-v6.json"),
    ("v7", "dataset-holdout-v7.json", "taxonomy-profiles-v7.json"),
    ("v8", "dataset-holdout-v8.json", "taxonomy-profiles-v8.json"),
    ("v8_attempt2", "dataset-holdout-v8-attempt2.json",
     "taxonomy-profiles-v8-attempt2.json"),
    ("v9", "dataset-holdout-v9.json", "taxonomy-profiles-v9.json"),
    ("v10", "dataset-holdout-v10.json", "taxonomy-profiles-v10.json"),
    ("v10_attempt2", "dataset-holdout-v10-attempt2.json",
     "taxonomy-profiles-v10-attempt2.json"),
    ("v11", "dataset-holdout-v11.json", "taxonomy-profiles-v11.json"),
    ("expanded90", "dataset-expanded90.json", None),
]


def profile_for(path, repo):
    if not path:
        return None
    try:
        data = json.loads((ROOT / "runs/benchmark" / path).read_text())
    except Exception:
        return None
    prof = data.get(repo)
    return prof if isinstance(prof, dict) and "cells" in prof else None


def score(rows, intent_guard):
    c = collections.Counter()
    for entry, prof in rows:
        rec = classify_v10(entry["item"], prof, intent_guard=intent_guard)
        c["n"] += 1
        c["correct"] += rec["predicted"] == entry["truth"]
        if entry["truth"] == "question":
            c["question_support"] += 1
            c["question_hits"] += rec["predicted"] == "question"
            c["question_secondary"] += (
                rec["predicted"] == "question"
                or rec["secondary_question"] == "question")
        if rec["predicted"] == "question" and entry["truth"] != "question":
            c["question_false_positives"] += 1
    return {
        "n": c["n"], "correct": c["correct"],
        "accuracy": round(c["correct"] / c["n"], 4) if c["n"] else None,
        "question_support": c["question_support"],
        "question_hits": c["question_hits"],
        "question_recall": (round(c["question_hits"] / c["question_support"], 4)
                            if c["question_support"] else None),
        "question_secondary_recall": (
            round(c["question_secondary"] / c["question_support"], 4)
            if c["question_support"] else None),
        "question_false_positives": c["question_false_positives"],
    }


def main():
    per_set = {}
    pooled_rows = []
    for name, dataset, profiles in SETS:
        entries = json.loads((ROOT / "runs/benchmark" / dataset).read_text())
        rows = [(e, profile_for(profiles, e["repo"])) for e in entries]
        pooled_rows += rows
        per_set[name] = {"legacy_v10": score(rows, False),
                         "intent_guard": score(rows, True)}
    proof_v7 = json.loads((ROOT / "runs/benchmark/proof-v7.json").read_text())
    out = {
        "date": "2026-12-19",
        "fresh_holdout_run": False,
        "limit": ("Existing labelled sets only; they informed the guard "
                  "design, so pooled gains are in sample mechanism "
                  "evidence, not a fresh generalisation claim."),
        "v7_recorded": {
            "question_recall_primary": proof_v7["holdout"]["v7"]
            ["per_category"]["question"]["recall"],
            "question_recall_secondary": proof_v7["holdout"]
            ["secondary_question_recall"],
            "base_question_recall": proof_v7["holdout"]["base_vote"]
            ["per_category"]["question"]["recall"],
            "promotions": len(proof_v7["holdout"]["promotions"]),
            "promotions_helped": sum(p["helped"] for p in
                                     proof_v7["holdout"]["promotions"]),
            "promotions_hurt": sum(p["hurt"] for p in
                                   proof_v7["holdout"]["promotions"]),
        },
        "per_set": per_set,
        "pooled": {"legacy_v10": score(pooled_rows, False),
                   "intent_guard": score(pooled_rows, True)},
    }
    dest = Path(__file__).with_name("question-guard-eval.json")
    dest.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"v7_recorded": out["v7_recorded"],
                      "pooled": out["pooled"],
                      "v7_rescored": per_set["v7"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
