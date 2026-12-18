#!/usr/bin/env python3
"""V10 docs and question repair benchmark, preregistered.

docs/BENCHMARK_V10_PREREGISTRATION.md was written before any v10
profile fetch, holdout fetch or scoring. Deterministic v10
signals plus two route question promotion, scored against the
current v5 signal base plus guarded v7 promotion on identical
fresh rows. Labels stripped, profile and holdout disjoint,
errors counted wrong, publish regardless, locally only.
"""
from __future__ import annotations
import argparse, json, sys, time, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import benchmark_v7 as v7
from repositter import github_api
from repositter.benchmark import heuristic_category, metrics, signal_category
from repositter.taxonomy import (build_semantics_profile, promote_v7,
                                 secondary_question_proposal, surface_cell)
from repositter.v10_classifier import classify_v10

ATTEMPTS = {
    1: ["storybookjs/storybook", "mui/material-ui", "gradio-app/gradio",
        "langchain-ai/langchain", "angular/angular",
        "tensorflow/tensorflow", "keras-team/keras",
        "streamlit/streamlit"],
    2: ["withastro/astro", "nuxt/nuxt", "remix-run/remix", "trpc/trpc",
        "TanStack/query", "chakra-ui/chakra-ui",
        "react-hook-form/react-hook-form", "vercel/vercel"]}
REPOS = ATTEMPTS[1]
HOLDOUT_PAGES = 1  # attempt 2 preregistration raises this to 3
LABEL_QUERIES = [("bug", "bug"), ("kind/bug", "bug"), ("type: bug", "bug"),
                 ("enhancement", "feature"), ("feature", "feature"),
                 ("kind/enhancement", "feature"),
                 ("documentation", "docs"), ("docs", "docs"),
                 ("kind/documentation", "docs"),
                 ("question", "question"), ("type: question", "question"),
                 ("kind/question", "question")]
LABEL_MAP = {**v7.LABEL_MAP, "kind/bug": "bug", "type: bug": "bug",
             "kind/enhancement": "feature",
             "kind/documentation": "docs", "type: question": "question",
             "kind/question": "question"}
PACE_SECONDS = 7


def mapped(labels):
    m = {LABEL_MAP[l] for l in labels if l in LABEL_MAP}
    return m.pop() if len(m) == 1 else None


def gh_get(path):
    for attempt in range(5):
        try:
            status, payload = github_api._request("GET", path)
        except Exception:
            if attempt == 4:
                raise
            time.sleep(10 * (attempt + 1)); continue
        if status != 403 or attempt == 4:
            return status, payload
        print("403 rate limited, waiting 65s", flush=True)
        time.sleep(65)


def assert_fresh():
    """No v10 slug was a scored or profile repository before."""
    hits = []
    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "repo" and value in REPOS:
                    hits.append((path, value))
                elif key in ("repos", "fresh_repos") and isinstance(value, list):
                    for slug in value:
                        if slug in REPOS:
                            hits.append((path, slug))
                elif key == "profiles" and isinstance(value, dict):
                    for slug in value:
                        if slug in REPOS:
                            hits.append((path, slug))
                else:
                    walk(value, path)
        elif isinstance(node, list):
            for value in node:
                walk(value, path)
    for path in sorted((ROOT / "runs/benchmark").glob("*")):
        if not path.is_file() or "v10" in path.name.lower():
            continue
        if path.suffix == ".json":
            try:
                walk(json.loads(path.read_text()), str(path.relative_to(ROOT)))
            except Exception:
                pass
    for path in sorted((ROOT / "docs").glob("BENCHMARK*PREREGISTRATION.md")):
        if "V10" in path.name:
            continue
        text = path.read_text(errors="ignore")
        for slug in REPOS:
            if slug in text:
                hits.append((str(path.relative_to(ROOT)), slug))
    assert not hits, f"fresh repos found in prior artifacts: {hits}"
    return hits


def fetch_profile(slug):
    rows, seen, scanned = [], set(), 0
    for sort in ("updated", "created"):
        for page in range(1, 3):
            q = urllib.parse.quote(f"repo:{slug} is:issue is:closed")
            status, payload = gh_get(
                f"/search/issues?q={q}&per_page=100&page={page}"
                f"&sort={sort}&order=desc")
            time.sleep(PACE_SECONDS)
            if status != 200 or not isinstance(payload, dict):
                print("profile fetch", slug, sort, page, "status", status, flush=True)
                break
            items = payload.get("items", [])
            if not items:
                break
            for raw in items:
                scanned += 1
                if "pull_request" in raw or raw["number"] in seen:
                    continue
                labels = [l["name"].lower() for l in raw.get("labels", [])]
                cat = mapped(labels)
                if not cat:
                    continue
                seen.add(raw["number"])
                rows.append({"number": raw["number"], "title": raw["title"],
                             "body_excerpt": (raw.get("body") or "")[:1200],
                             "category": cat, "maintainer_labels": labels})
    profile = build_semantics_profile(slug, rows)
    profile["scanned_closed_issues"] = scanned
    profile["sampled"] = rows
    return profile


def fetch_holdout(slug, per_class, exclude):
    rows, seen, taken = [], set(exclude), {}
    for label, truth in LABEL_QUERIES:
        if taken.get(truth, 0) >= per_class:
            continue
        items = []
        for page in range(1, HOLDOUT_PAGES + 1):
            if taken.get(truth, 0) + len(items) >= per_class and page > 1:
                break
            q = urllib.parse.quote(f'repo:{slug} is:issue is:closed label:"{label}"')
            status, payload = gh_get(
                f"/search/issues?q={q}&per_page=50&page={page}&sort=updated&order=desc")
            time.sleep(PACE_SECONDS)
            if status != 200 or not isinstance(payload, dict):
                print("holdout fetch", slug, label, "status", status, flush=True)
                break
            page_items = payload.get("items", [])
            items += page_items
            if len(page_items) < 50:
                break
            # Stop paging once enough unexcluded candidates exist.
            fresh = [r for r in items if r["number"] not in seen
                     and "pull_request" not in r]
            if len(fresh) >= per_class:
                break
        for raw in items:
            if taken.get(truth, 0) >= per_class:
                break
            if "pull_request" in raw or raw["number"] in seen:
                continue
            labels = [l["name"].lower() for l in raw.get("labels", [])]
            if mapped(labels) != truth:
                continue
            seen.add(raw["number"]); taken[truth] = taken.get(truth, 0) + 1
            rows.append({"repo": slug, "truth": truth,
                         "maintainer_labels": labels,
                         "item": {"number": raw["number"], "kind": "issue",
                                  "title": raw["title"],
                                  "body_excerpt": (raw.get("body") or "")[:1200],
                                  "labels": [], "author": "",
                                  "created_at": raw.get("created_at", ""),
                                  "comments": raw.get("comments", 0)},
                         "url": raw.get("html_url", "")})
    return rows


def score(rows, key):
    return metrics([dict(r, predicted=r[key], seconds=r.get("seconds", 0))
                    for r in rows])


def macro(m):
    vals = [m["per_category"][c]["recall"] for c in
            ("bug", "feature", "docs", "question")
            if m["per_category"][c]["support"]]
    return round(sum(vals) / len(vals), 4) if vals else None


def confusion(rows, key):
    out = {}
    for r in rows:
        out.setdefault(r["truth"], {}).setdefault(r[key], 0)
        out[r["truth"]][r[key]] += 1
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--per-class", type=int, default=4)
    p.add_argument("--attempt", type=int, default=1, choices=(1, 2))
    a = p.parse_args()
    global REPOS, HOLDOUT_PAGES
    REPOS = ATTEMPTS[a.attempt]
    HOLDOUT_PAGES = 3 if a.attempt == 2 else 1
    suffix = "" if a.attempt == 1 else "-attempt2"
    assert_fresh()
    cache = ROOT / f"runs/benchmark/taxonomy-profiles-v10{suffix}.json"
    profiles = json.loads(cache.read_text()) if cache.exists() else {}
    for slug in REPOS:
        if slug not in profiles:
            profiles[slug] = fetch_profile(slug)
            cache.write_text(json.dumps(profiles, indent=2))
        pr = profiles[slug]
        print("profile", slug, "n", pr["n"], pr["counts"],
              "scanned", pr.get("scanned_closed_issues"), flush=True)
    dataset_path = ROOT / f"runs/benchmark/dataset-holdout-v10{suffix}.json"
    if dataset_path.exists():
        entries = json.loads(dataset_path.read_text())
    else:
        entries = []
        for slug in REPOS:
            got = fetch_holdout(slug, a.per_class,
                                set(profiles[slug]["sampled_numbers"]))
            print("holdout", slug, len(got), flush=True)
            entries += got
            dataset_path.write_text(json.dumps(entries, indent=2))
    print("holdout total", len(entries), flush=True)
    rows, promotions = [], []
    for e in entries:
        item = e["item"]
        assert item["labels"] == [], "labels must be stripped"
        assert item["number"] not in set(profiles[e["repo"]]["sampled_numbers"]), \
            "holdout overlaps profile"
        started = time.time()
        try:
            v10 = classify_v10(item, profiles.get(e["repo"]))
        except Exception as exc:  # recorded as error, counted wrong
            v10 = {"base_predicted": "error", "predicted": "error",
                   "secondary_question": None, "signal_scores": {},
                   "zero_signal": False, "surface_cell": surface_cell(item),
                   "promotion": None, "error": str(exc)[:200]}
        seconds = round(time.time() - started, 6)
        current_base = signal_category(item, "v5")
        current_secondary = secondary_question_proposal(
            item, current_base, docs_guard=True)
        current, _, current_record = promote_v7(
            item, current_base, current_secondary,
            profiles.get(e["repo"]), docs_guard=True)
        row = {"repo": e["repo"], "number": item["number"], "url": e["url"],
               "title": item["title"], "body_excerpt": item["body_excerpt"],
               "truth": e["truth"], "maintainer_labels": e["maintainer_labels"],
               "route": "deterministic-v10", "seconds": seconds,
               "surface_cell": v10["surface_cell"],
               "current_base_predicted": current_base,
               "current_predicted": current,
               "current_secondary_question": current_secondary,
               "current_promotion": current_record,
               "v10_base_predicted": v10["base_predicted"],
               "v10_predicted": v10["predicted"],
               "v10_secondary_question": v10["secondary_question"],
               "v10_signal_scores": v10["signal_scores"],
               "v10_zero_signal": v10["zero_signal"],
               "v10_promotion": v10["promotion"]}
        if v10["promotion"]:
            promotions.append({"repo": e["repo"], "number": item["number"],
                               "truth": e["truth"],
                               "from": v10["promotion"]["from"],
                               "route": v10["promotion"]["route"],
                               "cell": v10["promotion"]["cell"],
                               "helped": v10["predicted"] == e["truth"]
                               and v10["base_predicted"] != e["truth"],
                               "hurt": v10["predicted"] != e["truth"]
                               and v10["base_predicted"] == e["truth"]})
        rows.append(row)
        print(row["repo"], row["number"], row["truth"], "current", current,
              "v10base", row["v10_base_predicted"],
              "v10", row["v10_predicted"], flush=True)
    cur = score(rows, "current_predicted")
    v10base = score(rows, "v10_base_predicted")
    v10m = score(rows, "v10_predicted")
    keyword = metrics([{"truth": e["truth"],
                        "predicted": heuristic_category(e["item"]),
                        "seconds": 0} for e in entries])
    q = [r for r in rows if r["truth"] == "question"]
    def secondary_recall(key, sec):
        return round(sum(r[key] == "question" or r[sec] == "question"
                         for r in q) / len(q), 4) if q else None
    def recall(m, c):
        return m["per_category"][c]["recall"]
    def support(m, c):
        return m["per_category"][c]["support"]
    decision = {
        "accuracy_at_least_5_points_above_current":
            v10m["accuracy"] >= cur["accuracy"] + 0.05,
        "macro_recall_above_current": macro(v10m) > macro(cur),
        "docs_recall_at_least_40_and_within_10_of_current":
            None if not support(v10m, "docs") else
            bool(recall(v10m, "docs") >= 0.40
                 and recall(v10m, "docs") >= recall(cur, "docs") - 0.10),
        "question_recall_above_20_and_at_or_above_current":
            None if not support(v10m, "question") else
            bool(recall(v10m, "question") > 0.20
                 and recall(v10m, "question") >= recall(cur, "question")),
        "feature_recall_at_or_above_current":
            None if not support(v10m, "feature") else
            bool(recall(v10m, "feature") >= recall(cur, "feature")),
        "bug_recall_at_least_50_where_support_at_least_4":
            None if support(v10m, "bug") < 4 else
            bool(recall(v10m, "bug") >= 0.50)}
    testable = [v for v in decision.values() if v is not None]
    decision["v10_success"] = bool(testable) and all(testable)
    verdict = "success" if decision["v10_success"] else "negative_or_mixed"
    proof = {"benchmark": "v10-docs-question-repair",
             "attempt": a.attempt,
             "preregistration": ("docs/BENCHMARK_V10_PREREGISTRATION.md"
                                 if a.attempt == 1 else
                                 "docs/BENCHMARK_V10_ATTEMPT2_PREREGISTRATION.md"),
             "route": "deterministic-v10, no model call",
             "fresh_repos": REPOS, "prior_artifact_slug_hits": [],
             "profiles": profiles,
             "holdout": {"repos": REPOS, "n": len(rows),
                         "yield_by_repo": {s: sum(r["repo"] == s for r in rows)
                                           for s in REPOS},
                         "current": cur, "v10_base": v10base, "v10": v10m,
                         "macro_recall": {"current": macro(cur),
                                          "v10_base": macro(v10base),
                                          "v10": macro(v10m)},
                         "keyword_baseline": keyword,
                         "confusion": {"current": confusion(rows, "current_predicted"),
                                       "v10": confusion(rows, "v10_predicted")},
                         "current_secondary_question_recall":
                             secondary_recall("current_predicted",
                                              "current_secondary_question"),
                         "v10_secondary_question_recall":
                             secondary_recall("v10_predicted",
                                              "v10_secondary_question"),
                         "promotions": promotions,
                         "errors": sum(r["v10_predicted"] == "error" for r in rows),
                         "rows": rows},
             "decision": decision, "verdict": verdict}
    out = ROOT / f"runs/benchmark/proof-v10{suffix}.json"
    out.write_text(json.dumps(proof, indent=2))
    print("n", len(rows), "current", cur["accuracy"],
          "v10base", v10base["accuracy"], "v10", v10m["accuracy"],
          "macro current", macro(cur), "v10", macro(v10m),
          "promotions", len(promotions), "verdict", verdict, flush=True)
    print("current per category", cur["per_category"], flush=True)
    print("v10 per category", v10m["per_category"], flush=True)
    print("decision", decision, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
