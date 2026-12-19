#!/usr/bin/env python3
"""V12 fresh repository deterministic holdout, preregistered.

See docs/BENCHMARK_V12_PREREGISTRATION.md. The repository list, sampling
rule, classifiers and decision rule were fixed before fetch. This script
uses public GitHub reads only and makes no model call.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from repositter import github_api  # noqa: E402
from repositter.benchmark import (  # noqa: E402
    heuristic_category,
    metrics,
    signal_category,
    signal_scores,
)
from repositter.taxonomy import secondary_question_proposal  # noqa: E402

REPOS = [
    "encode/starlette",
    "pallets/click",
    "python-poetry/poetry",
    "hashicorp/terraform",
    "kubernetes/minikube",
    "grafana/loki",
    "redis/redis",
    "elastic/elasticsearch",
]

LABEL_QUERIES = {
    "bug": ["bug"],
    "feature": ["enhancement", "feature"],
    "docs": ["documentation", "docs"],
    "question": ["question"],
}

LABEL_MAP = {
    "bug": "bug",
    "type: bug": "bug",
    "kind/bug": "bug",
    "c-bug": "bug",
    "t-bug": "bug",
    "enhancement": "feature",
    "feature": "feature",
    "feature request": "feature",
    "feature-request": "feature",
    "kind/enhancement": "feature",
    "c-enhancement": "feature",
    "type: enhancement": "feature",
    "documentation": "docs",
    "docs": "docs",
    "kind/documentation": "docs",
    "c-docs": "docs",
    "type: documentation": "docs",
    "question": "question",
    "type: question": "question",
    "kind/question": "question",
    "support": "question",
}


def prior_scored_or_profile_repos() -> set[str]:
    repos: set[str] = set()

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "repo" and isinstance(item, str) and "/" in item:
                    repos.add(item)
                elif key in ("repos", "fresh_repos") and isinstance(item, list):
                    repos.update(x for x in item if isinstance(x, str) and "/" in x)
                elif key == "profiles" and isinstance(item, dict):
                    repos.update(k for k in item if "/" in k)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in sorted((ROOT / "runs" / "benchmark").glob("*.json")):
        if path.name in ("dataset-holdout-v12.json", "proof-v12.json"):
            continue
        try:
            walk(json.loads(path.read_text()))
        except Exception:
            continue
    return repos


def assert_fresh() -> None:
    prior = prior_scored_or_profile_repos()
    hits = sorted(set(REPOS) & prior)
    assert not hits, f"v12 repositories scored or profiled before: {hits}"


def mapped_category(labels: list[str]) -> str | None:
    mapped = {LABEL_MAP[label] for label in labels if label in LABEL_MAP}
    return mapped.pop() if len(mapped) == 1 else None


def gh_get(path: str):
    last = (0, None)
    for attempt in range(4):
        status, payload = github_api._request("GET", path, auth=False)
        last = (status, payload)
        if status != 403 or attempt == 3:
            return last
        time.sleep(15 * (attempt + 1))
    return last


def fetch_repo(slug: str, per_class: int, fetch_log: list[dict]) -> list[dict]:
    owner, repo = slug.split("/", 1)
    rows: list[dict] = []
    seen: set[int] = set()
    taken = {category: 0 for category in LABEL_QUERIES}
    for truth, labels_to_try in LABEL_QUERIES.items():
        for label in labels_to_try:
            if taken[truth] >= per_class:
                break
            search = f'repo:{slug} is:issue is:closed label:"{label}"'
            query = urllib.parse.urlencode({
                "q": search,
                "per_page": 50,
                "sort": "updated",
                "order": "desc",
            })
            path = f"/search/issues?{query}"
            status, payload = gh_get(path)
            items = payload.get("items", []) if isinstance(payload, dict) else []
            fetch_log.append({
                "repo": slug,
                "truth": truth,
                "label": label,
                "status": status,
                "returned": len(items) if isinstance(items, list) else 0,
            })
            print("fetch", slug, truth, label, status, flush=True)
            if status != 200 or not isinstance(items, list):
                continue
            for raw in items:
                if taken[truth] >= per_class:
                    break
                number = raw.get("number")
                if not isinstance(number, int) or number in seen:
                    continue
                if "pull_request" in raw:
                    continue
                labels = [
                    str(item.get("name", "")).lower()
                    for item in raw.get("labels", [])
                    if isinstance(item, dict)
                ]
                if mapped_category(labels) != truth:
                    continue
                seen.add(number)
                taken[truth] += 1
                rows.append({
                    "repo": slug,
                    "truth": truth,
                    "maintainer_labels": labels,
                    "url": raw.get("html_url", ""),
                    "item": {
                        "number": number,
                        "kind": "issue",
                        "title": raw.get("title", ""),
                        "body_excerpt": (raw.get("body") or "")[:1200],
                        "labels": [],
                        "author": "",
                        "created_at": raw.get("created_at", ""),
                        "comments": raw.get("comments", 0),
                    },
                })
            time.sleep(7)
    return rows


def score(entries: list[dict], fetch_log: list[dict]) -> dict:
    rows = []
    for entry in entries:
        item = entry["item"]
        started = time.monotonic()
        primary = signal_category(item, "v5")
        secondary = secondary_question_proposal(item, primary)
        rows.append({
            "repo": entry["repo"],
            "number": item["number"],
            "url": entry["url"],
            "title": item["title"],
            "truth": entry["truth"],
            "maintainer_labels": entry["maintainer_labels"],
            "predicted": primary,
            "secondary_question": secondary,
            "signal_scores": signal_scores(item, "v5"),
            "signal_v2_predicted": signal_category(item, "v2"),
            "keyword_predicted": heuristic_category(item),
            "seconds": round(time.monotonic() - started, 6),
        })

    def as_rows(key):
        return [dict(row, predicted=row[key]) for row in rows]

    primary_metrics = metrics(rows)
    keyword_metrics = metrics(as_rows("keyword_predicted"))
    question_rows = [row for row in rows if row["truth"] == "question"]
    secondary_recall = (
        round(sum(
            row["predicted"] == "question"
            or row["secondary_question"] == "question"
            for row in question_rows
        ) / len(question_rows), 4)
        if question_rows else None
    )
    per_category = primary_metrics["per_category"]
    decision = {
        "at_least_64_rows": len(rows) >= 64,
        "question_support_at_least_12": len(question_rows) >= 12,
        "accuracy_at_least_55_percent": primary_metrics["accuracy"] >= 0.55,
        "accuracy_10_points_above_keyword": (
            primary_metrics["accuracy"] >= keyword_metrics["accuracy"] + 0.10
        ),
        "question_recall_at_least_30_percent": (
            (per_category["question"]["recall"] or 0) >= 0.30
        ),
        "docs_recall_at_least_40_percent": (
            (per_category["docs"]["recall"] or 0) >= 0.40
        ),
        "bug_recall_at_least_50_percent": (
            (per_category["bug"]["recall"] or 0) >= 0.50
        ),
    }
    decision["v12_positive"] = all(decision.values())
    yield_by_repo = {}
    for slug in REPOS:
        repo_rows = [row for row in rows if row["repo"] == slug]
        yield_by_repo[slug] = {
            "n": len(repo_rows),
            "by_truth": {
                category: sum(row["truth"] == category for row in repo_rows)
                for category in LABEL_QUERIES
            },
        }
    return {
        "benchmark": "v12-fresh-repository-deterministic-holdout",
        "preregistration": "docs/BENCHMARK_V12_PREREGISTRATION.md",
        "fresh_repos": REPOS,
        "prior_artifact_slug_hits": [],
        "route": "deterministic signal v5, no model call",
        "fetch_log": fetch_log,
        "holdout": {
            "repos": REPOS,
            "n": len(rows),
            "yield_by_repo": yield_by_repo,
            "signal_v5": primary_metrics,
            "signal_v2": metrics(as_rows("signal_v2_predicted")),
            "keyword_baseline": keyword_metrics,
            "secondary_question_recall": secondary_recall,
            "rows": rows,
        },
        "decision": decision,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-class", type=int, default=3)
    parser.add_argument("--dataset", default="runs/benchmark/dataset-holdout-v12.json")
    parser.add_argument("--out", default="runs/benchmark/proof-v12.json")
    parser.add_argument("--fetch-log", default="runs/benchmark/fetch-log-v12.json")
    args = parser.parse_args()

    assert_fresh()
    dataset_path = ROOT / args.dataset
    fetch_log_path = ROOT / args.fetch_log
    if dataset_path.exists() and fetch_log_path.exists():
        entries = json.loads(dataset_path.read_text())
        fetch_log = json.loads(fetch_log_path.read_text())
    else:
        entries = []
        fetch_log = []
        for slug in REPOS:
            got = fetch_repo(slug, args.per_class, fetch_log)
            print("holdout", slug, len(got), flush=True)
            entries.extend(got)
            dataset_path.write_text(json.dumps(entries, indent=2))
            fetch_log_path.write_text(json.dumps(fetch_log, indent=2))
    proof = score(entries, fetch_log)
    (ROOT / args.out).write_text(json.dumps(proof, indent=2))
    holdout = proof["holdout"]
    print(
        "v12 n", holdout["n"],
        "signal_v5", holdout["signal_v5"]["accuracy"],
        "keyword", holdout["keyword_baseline"]["accuracy"],
        "question", holdout["signal_v5"]["per_category"]["question"],
        "secondary_question_recall", holdout["secondary_question_recall"],
        "decision", proof["decision"],
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
