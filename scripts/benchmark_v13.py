#!/usr/bin/env python3
"""V13 guard confirmation holdout, preregistered.

See docs/BENCHMARK_V13_PREREGISTRATION.md. Repository list, sampling
rule, arms and decision rule were fixed before fetch. Public GitHub
reads only, unauthenticated, paced. No model call, no threshold
tuning, no repository substitution, no support label in question
truth. Scoring happens once after dataset freeze; per row
predictions are written to the proof, not printed before it.
"""
from __future__ import annotations

import json
import math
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
)
from repositter.taxonomy import (  # noqa: E402
    build_semantics_profile,
    promote_v7,
    secondary_question_proposal,
)
from repositter.v10_classifier import classify_v10  # noqa: E402

PRIMARY = [
    "godotengine/godot", "scipy/scipy", "yt-dlp/yt-dlp",
    "nextcloud/server", "mastodon/mastodon", "duckdb/duckdb",
    "boto/boto3", "opencv/opencv", "helm/helm",
    "discourse/discourse", "immich-app/immich", "cilium/cilium",
    "istio/istio", "syncthing/syncthing", "zulip/zulip",
    "caddyserver/caddy",
]
RESERVE = [
    "rclone/rclone", "pola-rs/polars", "ray-project/ray",
    "mlflow/mlflow", "tauri-apps/tauri", "bitcoin/bitcoin",
    "ethereum/go-ethereum", "meilisearch/meilisearch",
]
PER_CLASS = 5
PACE_SECONDS = 7
CATEGORIES = ("bug", "feature", "docs", "question")

# Canonical label variants, based on the v12 map with support removed
# from question truth as preregistered, plus the type prefixed docs
# and feature request variants. Query order is fixed here, before
# fetch. A category stops being queried once it reaches PER_CLASS.
LABEL_QUERIES = {
    "bug": ["bug", "type: bug", "kind/bug", "c-bug", "t-bug"],
    "feature": ["enhancement", "feature", "feature request",
                "feature-request", "kind/enhancement", "c-enhancement",
                "type: enhancement", "type: feature request"],
    "docs": ["documentation", "docs", "kind/documentation", "c-docs",
             "type: documentation", "type: docs"],
    "question": ["question", "type: question", "kind/question"],
}
LABEL_MAP = {label: truth for truth, labels in LABEL_QUERIES.items()
             for label in labels}
assert "support" not in LABEL_MAP and "type: support" not in LABEL_MAP

PROFILES_PATH = ROOT / "runs/benchmark/taxonomy-profiles-v13.json"
DATASET_PATH = ROOT / "runs/benchmark/dataset-holdout-v13.json"
FETCH_LOG_PATH = ROOT / "runs/benchmark/fetch-log-v13.json"
PROOF_PATH = ROOT / "runs/benchmark/proof-v13.json"


def mapped_category(labels):
    mapped = {LABEL_MAP[label] for label in labels if label in LABEL_MAP}
    return mapped.pop() if len(mapped) == 1 else None


def prior_orgs_and_repos():
    """Organisations and slugs in prior benchmark artifacts."""
    orgs, repos = set(), set()

    def add(slug):
        if isinstance(slug, str) and "/" in slug:
            repos.add(slug)
            orgs.add(slug.split("/", 1)[0].lower())

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "repo":
                    add(item)
                elif key in ("repos", "fresh_repos") and isinstance(item, list):
                    for slug in item:
                        add(slug)
                elif key == "profiles" and isinstance(item, dict):
                    for slug in item:
                        add(slug)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in sorted((ROOT / "runs/benchmark").glob("*.json")):
        if "v13" in path.name:
            continue
        try:
            walk(json.loads(path.read_text()))
        except Exception:
            continue
    return orgs, repos


def assert_fresh():
    orgs, repos = prior_orgs_and_repos()
    chosen = PRIMARY + RESERVE
    slug_hits = sorted(set(chosen) & repos)
    org_hits = sorted({slug for slug in chosen
                       if slug.split("/", 1)[0].lower() in orgs})
    assert not slug_hits, f"v13 slugs in prior artifacts: {slug_hits}"
    assert not org_hits, f"v13 organisation overlap: {org_hits}"
    return {"prior_org_count": len(orgs), "prior_repo_count": len(repos),
            "slug_hits": slug_hits, "org_hits": org_hits}


def gh_get(path, fetch_log, meta):
    for attempt in range(6):
        try:
            status, payload = github_api._request(
                "GET", path, auth=False, fallback_unauth=False)
        except Exception as exc:
            status, payload = 0, {"message": str(exc)[:200]}
        items = payload.get("items") if isinstance(payload, dict) else None
        fetch_log.append({**meta, "attempt": attempt, "status": status,
                          "returned": len(items) if isinstance(items, list) else 0,
                          "total_count": payload.get("total_count")
                          if isinstance(payload, dict) else None})
        FETCH_LOG_PATH.write_text(json.dumps(fetch_log, indent=2))
        if status == 200:
            time.sleep(PACE_SECONDS)
            return status, payload
        if status in (403, 429) and attempt < 5:
            print("rate limited", meta, "waiting 65s", flush=True)
            time.sleep(65)
            continue
        time.sleep(PACE_SECONDS)
        return status, payload
    return status, payload


def search(slug, extra, page, sort, fetch_log, meta):
    q = urllib.parse.quote(f"repo:{slug} is:issue is:closed {extra}".strip())
    path = (f"/search/issues?q={q}&per_page=100&page={page}"
            f"&sort={sort}&order=desc")
    return gh_get(path, fetch_log, meta)


def labels_of(raw):
    return [str(item.get("name", "")).lower()
            for item in raw.get("labels", []) if isinstance(item, dict)]


def fetch_profile(slug, fetch_log):
    """Disjoint maintainer history, same scan shape as v10."""
    rows, seen, scanned = [], set(), 0
    for sort in ("updated", "created"):
        for page in range(1, 3):
            status, payload = search(
                slug, "", page, sort, fetch_log,
                {"repo": slug, "purpose": "profile", "sort": sort,
                 "page": page})
            if status != 200 or not isinstance(payload, dict):
                print("profile fetch", slug, sort, page, status, flush=True)
                break
            items = payload.get("items", [])
            if not items:
                break
            for raw in items:
                scanned += 1
                if "pull_request" in raw or raw["number"] in seen:
                    continue
                labels = labels_of(raw)
                category = mapped_category(labels)
                if not category:
                    continue
                seen.add(raw["number"])
                rows.append({
                    "number": raw["number"], "title": raw.get("title", ""),
                    "body_excerpt": (raw.get("body") or "")[:1200],
                    "category": category, "maintainer_labels": labels})
    profile = build_semantics_profile(slug, rows)
    profile["scanned_closed_issues"] = scanned
    profile["sampled"] = rows
    return profile


def fetch_holdout(slug, exclude, fetch_log):
    rows, seen = [], set(exclude)
    taken = {category: 0 for category in CATEGORIES}
    for truth in CATEGORIES:
        for label in LABEL_QUERIES[truth]:
            if taken[truth] >= PER_CLASS:
                break
            for page in range(1, 4):
                if taken[truth] >= PER_CLASS:
                    break
                status, payload = search(
                    slug, f'label:"{label}"', page, "updated", fetch_log,
                    {"repo": slug, "purpose": "holdout", "truth": truth,
                     "label": label, "page": page})
                if status != 200 or not isinstance(payload, dict):
                    print("holdout fetch", slug, truth, label, page,
                          status, flush=True)
                    break
                items = payload.get("items", [])
                if not items:
                    break
                for raw in items:
                    if taken[truth] >= PER_CLASS:
                        break
                    number = raw.get("number")
                    if not isinstance(number, int) or number in seen:
                        continue
                    if "pull_request" in raw:
                        continue
                    labels = labels_of(raw)
                    if mapped_category(labels) != truth:
                        continue
                    seen.add(number)
                    taken[truth] += 1
                    body = raw.get("body") or ""
                    rows.append({
                        "repo": slug, "truth": truth,
                        "maintainer_labels": labels,
                        "fetching_label": label,
                        "state_reason": raw.get("state_reason"),
                        "author_login": (raw.get("user") or {}).get("login", ""),
                        "body_length": len(body),
                        "url": raw.get("html_url", ""),
                        "item": {
                            "number": number, "kind": "issue",
                            "title": raw.get("title", ""),
                            "body_excerpt": body[:1200],
                            "labels": [], "author": "",
                            "created_at": raw.get("created_at", ""),
                            "comments": raw.get("comments", 0)}})
                if len(items) < 100:
                    break
    return rows


def support_counts(entries):
    return {"total": len(entries),
            "question": sum(e["truth"] == "question" for e in entries),
            "by_truth": {c: sum(e["truth"] == c for e in entries)
                         for c in CATEGORIES}}


def gates_met(counts):
    return counts["total"] >= 64 and counts["question"] >= 16


def wilson_interval(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, centre - margin), 4),
            round(min(1.0, centre + margin), 4)]


def score(entries, profiles, fetch_log, freshness, reserve_fetched):
    rows = []
    for entry in entries:
        item = entry["item"]
        assert item["labels"] == [], "labels must be stripped"
        profile = profiles.get(entry["repo"])
        assert item["number"] not in set(profile["sampled_numbers"]), \
            "holdout overlaps profile"
        started = time.monotonic()
        arm_a = classify_v10(item, profile, intent_guard=True)
        arm_b = classify_v10(item, profile, intent_guard=False)
        c_base = signal_category(item, "v5")
        c_secondary = secondary_question_proposal(item, c_base, docs_guard=True)
        c_final, _, c_promotion = promote_v7(
            item, c_base, c_secondary, profile, docs_guard=True)
        rows.append({
            "repo": entry["repo"], "number": item["number"],
            "url": entry["url"], "title": item["title"],
            "truth": entry["truth"],
            "maintainer_labels": entry["maintainer_labels"],
            "fetching_label": entry["fetching_label"],
            "state_reason": entry["state_reason"],
            "author_login": entry["author_login"],
            "body_length": entry["body_length"],
            "surface_cell": arm_a["surface_cell"],
            "a_base_predicted": arm_a["base_predicted"],
            "a_predicted": arm_a["predicted"],
            "a_secondary_question": arm_a["secondary_question"],
            "a_promotion": arm_a["promotion"],
            "b_base_predicted": arm_b["base_predicted"],
            "b_predicted": arm_b["predicted"],
            "b_secondary_question": arm_b["secondary_question"],
            "b_promotion": arm_b["promotion"],
            "c_base_predicted": c_base,
            "c_predicted": c_final,
            "c_secondary_question": c_secondary,
            "c_promotion": c_promotion,
            "d_predicted": heuristic_category(item),
            "seconds": round(time.monotonic() - started, 6)})

    def arm_metrics(key):
        return metrics([dict(r, predicted=r[key]) for r in rows])

    arms = {name: arm_metrics(f"{name}_predicted") for name in "abcd"}
    counts = support_counts(entries)

    def correct(name):
        return arms[name]["correct"]

    def q_hits(name):
        return sum(r[f"{name}_predicted"] == "question"
                   and r["truth"] == "question" for r in rows)

    def q_fp(name):
        return sum(r[f"{name}_predicted"] == "question"
                   and r["truth"] != "question" for r in rows)

    def recall_rows(name, category):
        return sum(r[f"{name}_predicted"] == category
                   and r["truth"] == category for r in rows)

    support_ok = gates_met(counts)
    strict = (correct("a") > correct("b") or q_hits("a") > q_hits("b")
              or q_fp("a") < q_fp("b"))
    guard_checks = {
        "a_correct_at_least_b": correct("a") >= correct("b"),
        "a_question_hits_at_least_b": q_hits("a") >= q_hits("b"),
        "a_question_fp_at_most_b": q_fp("a") <= q_fp("b"),
        "at_least_one_strict": strict,
        "bug_recall_rows_within_one": recall_rows("a", "bug")
            >= recall_rows("b", "bug") - 1,
        "feature_recall_rows_within_one": recall_rows("a", "feature")
            >= recall_rows("b", "feature") - 1,
        "docs_recall_rows_within_one": recall_rows("a", "docs")
            >= recall_rows("b", "docs") - 1,
    }
    guard_confirmed = bool(support_ok and all(guard_checks.values()))
    adoptable = bool(support_ok and correct("a") >= correct("c") - 2)

    def promotions(name):
        out = {}
        for r in rows:
            promo = r.get(f"{name}_promotion")
            if not promo:
                continue
            route = promo.get("route") or "v7_promotion"
            bucket = out.setdefault(route, {"fired": 0, "helped": 0, "hurt": 0})
            bucket["fired"] += 1
            base = r[f"{name}_base_predicted"]
            if r[f"{name}_predicted"] == r["truth"] and base != r["truth"]:
                bucket["helped"] += 1
            if r[f"{name}_predicted"] != r["truth"] and base == r["truth"]:
                bucket["hurt"] += 1
        return out

    def discordant(left, right):
        return {
            f"{left}_correct_{right}_wrong": sum(
                r[f"{left}_predicted"] == r["truth"]
                and r[f"{right}_predicted"] != r["truth"] for r in rows),
            f"{right}_correct_{left}_wrong": sum(
                r[f"{right}_predicted"] == r["truth"]
                and r[f"{left}_predicted"] != r["truth"] for r in rows),
        }

    def yield_by_repo(slugs):
        out = {}
        for slug in slugs:
            repo_rows = [r for r in rows if r["repo"] == slug]
            out[slug] = {"n": len(repo_rows),
                         "by_truth": {c: sum(r["truth"] == c for r in repo_rows)
                                      for c in CATEGORIES}}
        return out

    verdict = ("guard_confirmed" if guard_confirmed
               else "inconclusive_support_gates" if not support_ok
               else "negative_or_mixed")
    return {
        "benchmark": "v13-guard-confirmation-holdout",
        "preregistration": "docs/BENCHMARK_V13_PREREGISTRATION.md",
        "route": "deterministic arms A B C D, no model call",
        "primary_repos": PRIMARY,
        "reserve_repos": RESERVE,
        "reserve_fetched": reserve_fetched,
        "freshness": freshness,
        "label_queries": LABEL_QUERIES,
        "per_class_cap": PER_CLASS,
        "support": counts,
        "profiles": {slug: {k: v for k, v in p.items() if k != "sampled"}
                     for slug, p in profiles.items()},
        "profile_summary": {
            slug: {"n": p["n"], "counts": p["counts"],
                   "question_prior": p["prior"].get("question", 0),
                   "scanned_closed_issues": p.get("scanned_closed_issues")}
            for slug, p in profiles.items()},
        "fetch_log": fetch_log,
        "holdout": {
            "n": len(rows),
            "yield_by_repo": yield_by_repo(
                PRIMARY + (RESERVE if reserve_fetched else [])),
            "arms": {
                "a_current_v10_guard_on": arms["a"],
                "b_legacy_v10_guard_off": arms["b"],
                "c_signal_v5_v7_promotion_docs_guard": arms["c"],
                "d_keyword_baseline": arms["d"],
            },
            "question_counts": {
                name: {"hits": q_hits(name), "false_positives": q_fp(name)}
                for name in "abcd"},
            "wilson_accuracy": {
                name: wilson_interval(correct(name), len(rows))
                for name in "abcd"},
            "wilson_question_recall": {
                name: wilson_interval(q_hits(name), counts["question"])
                for name in "abcd"},
            "promotions": {name: promotions(name) for name in "abc"},
            "paired_discordant": {"a_vs_b": discordant("a", "b"),
                                  "a_vs_c": discordant("a", "c")},
            "rows": rows,
        },
        "decision": {
            "support_gates_met": support_ok,
            "guard_checks": guard_checks,
            "guard_confirmed": guard_confirmed,
            "adoptable_vs_prior_default": adoptable,
            "a_minus_c_correct": correct("a") - correct("c"),
        },
        "verdict": verdict,
    }


def main() -> int:
    freshness = assert_fresh()
    print("freshness ok", freshness, flush=True)
    profiles = (json.loads(PROFILES_PATH.read_text())
                if PROFILES_PATH.exists() else {})
    dataset = (json.loads(DATASET_PATH.read_text())
               if DATASET_PATH.exists()
               else {"stage": "primary", "entries": [], "done_repos": []})
    fetch_log = (json.loads(FETCH_LOG_PATH.read_text())
                 if FETCH_LOG_PATH.exists() else [])

    def run_stage(slugs):
        for slug in slugs:
            if slug in dataset["done_repos"]:
                continue
            if slug not in profiles:
                profiles[slug] = fetch_profile(slug, fetch_log)
                PROFILES_PATH.write_text(json.dumps(profiles, indent=2))
            profile = profiles[slug]
            print("profile", slug, "n", profile["n"], profile["counts"],
                  "question_prior", profile["prior"].get("question", 0),
                  flush=True)
            got = fetch_holdout(
                slug, set(profile["sampled_numbers"]), fetch_log)
            dataset["entries"].extend(got)
            dataset["done_repos"].append(slug)
            DATASET_PATH.write_text(json.dumps(dataset, indent=2))
            print("holdout", slug, len(got),
                  "support", support_counts(dataset["entries"]), flush=True)

    if dataset["stage"] == "primary":
        run_stage(PRIMARY)
        counts = support_counts(dataset["entries"])
        print("primary support", counts, flush=True)
        dataset["stage"] = "frozen" if gates_met(counts) else "reserve"
        dataset["primary_support"] = counts
        DATASET_PATH.write_text(json.dumps(dataset, indent=2))
    reserve_fetched = dataset["stage"] in ("reserve", "frozen") and bool(
        set(dataset["done_repos"]) & set(RESERVE))
    if dataset["stage"] == "reserve":
        run_stage(RESERVE)
        reserve_fetched = True
        dataset["stage"] = "frozen"
        DATASET_PATH.write_text(json.dumps(dataset, indent=2))
    counts = support_counts(dataset["entries"])
    print("frozen support", counts, "reserve_fetched", reserve_fetched,
          flush=True)
    proof = score(dataset["entries"], profiles, fetch_log, freshness,
                  reserve_fetched)
    PROOF_PATH.write_text(json.dumps(proof, indent=2))
    arms = proof["holdout"]["arms"]
    for name, arm in arms.items():
        print(name, "correct", arm["correct"], "/", arm["n"],
              "accuracy", arm["accuracy"],
              "per_category", arm["per_category"], flush=True)
    print("question_counts", proof["holdout"]["question_counts"], flush=True)
    print("promotions", proof["holdout"]["promotions"], flush=True)
    print("discordant", proof["holdout"]["paired_discordant"], flush=True)
    print("decision", proof["decision"], "verdict", proof["verdict"],
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
