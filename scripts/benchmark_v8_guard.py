#!/usr/bin/env python3
"""V8 fresh confirmation of the v7 docs guard, preregistered.

docs/BENCHMARK_V8_GUARD_CONFIRMATION_PREREGISTRATION.md was written
before any v8 fetch or scoring. Deterministic v5 signal base vote,
same route the v7 holdout used. Base, v7 unguarded and v7 guarded
are scored on identical fresh rows; the only difference between
unguarded and guarded is the docs guard.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/"scripts"))
import benchmark_v7 as v7
from repositter.benchmark import heuristic_category, metrics, signal_category
from repositter.taxonomy import promote_v7, secondary_question_proposal, surface_cell

ATTEMPTS={
 1:["eslint/eslint","jupyterlab/jupyterlab","webpack/webpack",
    "prometheus/prometheus","docker/compose","ansible/ansible",
    "home-assistant/core","ant-design/ant-design"],
 2:["biomejs/biome","oven-sh/bun","pnpm/pnpm","flutter/flutter",
    "ziglang/zig","npm/cli","oxc-project/oxc","vercel/turborepo"]}
REPOS=ATTEMPTS[1]

def assert_fresh():
    hits=[]
    for base in (ROOT/"runs/benchmark",ROOT/"docs"):
        for path in sorted(base.glob("*")):
            if not path.is_file() or "v8" in path.name.lower(): continue
            if path.suffix not in (".json",".jsonl",".md"): continue
            text=path.read_text(errors="ignore")
            for slug in REPOS:
                if slug in text: hits.append((str(path.relative_to(ROOT)),slug))
    assert not hits, f"fresh repos found in prior artifacts: {hits}"
    return hits

def score(rows,key):
    return metrics([dict(r,predicted=r[key],seconds=0) for r in rows])

def main():
    p=argparse.ArgumentParser(); p.add_argument("--per-class",type=int,default=6); p.add_argument("--attempt",type=int,default=1,choices=(1,2))
    a=p.parse_args()
    global REPOS; REPOS=ATTEMPTS[a.attempt]
    assert_fresh()
    suffix="" if a.attempt==1 else "-attempt2"
    cache=ROOT/f"runs/benchmark/taxonomy-profiles-v8{suffix}.json"
    profiles=json.loads(cache.read_text()) if cache.exists() else {}
    for slug in REPOS:
        if slug not in profiles:
            profiles[slug]=v7.fetch_profile(slug,set())
            cache.write_text(json.dumps(profiles,indent=2))
        pr=profiles[slug]
        print("profile",slug,"n",pr["n"],pr["counts"],"scanned",pr.get("scanned_closed_issues"),flush=True)
    dataset_path=ROOT/f"runs/benchmark/dataset-holdout-v8{suffix}.json"
    if dataset_path.exists(): entries=json.loads(dataset_path.read_text())
    else:
        entries=[]
        for slug in REPOS:
            got=v7.fetch_holdout(slug,a.per_class,set(profiles[slug]["sampled_numbers"]))
            print("holdout",slug,len(got),flush=True); entries+=got
        dataset_path.write_text(json.dumps(entries,indent=2))
    print("holdout total",len(entries),flush=True)
    rows=[]; promotions=[]; blocked=[]
    for e in entries:
        item=e["item"]; base=signal_category(item,"v5")
        out={}
        for name,guard in (("unguarded",False),("guarded",True)):
            secondary=secondary_question_proposal(item,base,docs_guard=guard)
            primary,new_secondary,record=promote_v7(item,base,secondary,profiles.get(e["repo"]),docs_guard=guard)
            out[name]=(primary,secondary,new_secondary,record)
        row={"repo":e["repo"],"number":item["number"],"url":e["url"],
          "title":item["title"],"body_excerpt":item["body_excerpt"],"truth":e["truth"],
          "maintainer_labels":e["maintainer_labels"],"route":"deterministic-signal-v5",
          "surface_cell":surface_cell(item),"base_predicted":base,
          "unguarded_predicted":out["unguarded"][0],"guarded_predicted":out["guarded"][0],
          "unguarded_secondary_question":out["unguarded"][1],
          "guarded_secondary_question":out["guarded"][1],
          "unguarded_promotion":out["unguarded"][3],"guarded_promotion":out["guarded"][3]}
        for name in ("unguarded","guarded"):
            record=out[name][3]
            if record: promotions.append({"classifier":name,"repo":e["repo"],
              "number":item["number"],"truth":e["truth"],"from":record["from"],
              "to":"question","cell":record["cell"],
              "helped":out[name][0]==e["truth"] and base!=e["truth"],
              "hurt":out[name][0]!=e["truth"] and base==e["truth"]})
        if out["unguarded"][3] and not out["guarded"][3]:
            blocked.append({"repo":e["repo"],"number":item["number"],"truth":e["truth"],
              "base_predicted":base,"cell":out["unguarded"][3]["cell"],
              "guard_helped":e["truth"]=="docs","guard_hurt":e["truth"]=="question"})
        rows.append(row)
        print(row["repo"],row["number"],row["truth"],"base",base,
              "unguarded",row["unguarded_predicted"],"guarded",row["guarded_predicted"],flush=True)
    base_m=score(rows,"base_predicted"); ung_m=score(rows,"unguarded_predicted"); gua_m=score(rows,"guarded_predicted")
    keyword=metrics([{"truth":e["truth"],"predicted":heuristic_category(e["item"]),"seconds":0} for e in entries])
    q=[r for r in rows if r["truth"]=="question"]
    def secondary_recall(key,sec):
        return round(sum(r[key]=="question" or r[sec]=="question" for r in q)/len(q),4) if q else None
    decision={
      "at_least_one_blocked":len(blocked)>=1,
      "at_least_one_blocked_docs_truth":any(b["truth"]=="docs" for b in blocked),
      "guarded_accuracy_at_or_above_unguarded":gua_m["accuracy"]>=ung_m["accuracy"],
      "guarded_docs_recall_at_or_above_unguarded":(gua_m["per_category"]["docs"]["recall"] or 0)>=(ung_m["per_category"]["docs"]["recall"] or 0),
      "guarded_question_recall_at_or_above_unguarded":(gua_m["per_category"]["question"]["recall"] or 0)>=(ung_m["per_category"]["question"]["recall"] or 0)}
    decision["guard_confirmed"]=all(decision.values())
    if decision["guard_confirmed"]: verdict="confirmed"
    elif not (decision["guarded_accuracy_at_or_above_unguarded"]
              and decision["guarded_docs_recall_at_or_above_unguarded"]
              and decision["guarded_question_recall_at_or_above_unguarded"]):
        verdict="failed_fresh_confirmation"
    else: verdict="neutral_or_inconclusive"
    yield_by_repo={slug:sum(r["repo"]==slug for r in rows) for slug in REPOS}
    proof={"benchmark":"v8-docs-guard-fresh-confirmation",
      "preregistration":("docs/BENCHMARK_V8_GUARD_CONFIRMATION_PREREGISTRATION.md"
        if a.attempt==1 else "docs/BENCHMARK_V8_GUARD_REPLICATION_PREREGISTRATION.md"),
      "attempt":a.attempt,
      "route":"deterministic-signal-v5, no model call, same base route as v7 holdout",
      "fresh_repos":REPOS,"prior_artifact_slug_hits":[],
      "profiles":profiles,
      "holdout":{"repos":REPOS,"n":len(rows),"yield_by_repo":yield_by_repo,
        "base_vote":base_m,"v7_unguarded":ung_m,"v7_guarded":gua_m,
        "keyword_baseline":keyword,
        "unguarded_secondary_question_recall":secondary_recall("unguarded_predicted","unguarded_secondary_question"),
        "guarded_secondary_question_recall":secondary_recall("guarded_predicted","guarded_secondary_question"),
        "promotions":promotions,"guard_blocked_promotions":blocked,"rows":rows},
      "decision":decision,"verdict":verdict}
    out=ROOT/f"runs/benchmark/proof-v8-guard-confirmation{suffix}.json"
    out.write_text(json.dumps(proof,indent=2))
    print("n",len(rows),"base",base_m["accuracy"],"unguarded",ung_m["accuracy"],
          "guarded",gua_m["accuracy"],"blocked",len(blocked),"verdict",verdict,flush=True)
    print("guarded per category",gua_m["per_category"],flush=True)
    print("unguarded per category",ung_m["per_category"],flush=True)
    return 0
if __name__=="__main__": raise SystemExit(main())
