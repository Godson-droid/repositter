#!/usr/bin/env python3
"""V7 repo label semantics benchmark, preregistered."""
from __future__ import annotations
import argparse, json, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from repositter import github_api
from repositter.benchmark import (CalibratedEnsembleClassifier, heuristic_category,
  metrics, modelled_cost, signal_category, LABEL_TO_CATEGORY_V6)
from repositter.taxonomy import (build_semantics_profile, promote_v7,
  secondary_question_proposal, surface_cell)

REPOS=["astral-sh/ruff","facebook/react","pytorch/pytorch","rust-lang/rust",
       "golang/go","nodejs/node","denoland/deno","microsoft/TypeScript"]
LABEL_MAP={**LABEL_TO_CATEGORY_V6,
 "bug":"bug","type: bug":"bug","c-bug":"bug","kind/bug":"bug","t-bug":"bug",
 "feature":"feature","enhancement":"feature","feature request":"feature",
 "feature-request":"feature","kind/enhancement":"feature","c-enhancement":"feature",
 "documentation":"docs","docs":"docs","kind/documentation":"docs","c-docs":"docs",
 "question":"question","type: question":"question","kind/question":"question",
 "support":"question","needs triage":"question"}
# needs triage is not a category; remove to avoid gaming
del LABEL_MAP["needs triage"]
QUERIES=[("bug","bug"),("enhancement","feature"),("feature","feature"),("documentation","docs"),("question","question")]

def gh_get(path):
    for attempt in range(4):
        try: status,payload=github_api._request("GET",path)
        except Exception:
            if attempt==3: raise
            time.sleep(5*(attempt+1)); continue
        if status!=403 or attempt==3: return status,payload
        time.sleep(30)

def mapped(labels):
    m={LABEL_MAP[l] for l in labels if l in LABEL_MAP}
    return m.pop() if len(m)==1 else None

def prior_numbers():
    prior={}
    def add(repo,num): prior.setdefault(repo,set()).add(num)
    for name in ("proof-v4.json","proof-v5.json","proof-v6.json"):
        p=ROOT/"runs/benchmark"/name
        if not p.exists(): continue
        data=json.loads(p.read_text())
        for r in (data.get("holdout") or {}).get("rows",[]): add(r["repo"],r["number"])
        for slug,prof in data.get("profiles",{}).items():
            if isinstance(prof,dict) and "sampled_numbers" in prof:
                for n in prof["sampled_numbers"]: add(slug,n)
            elif isinstance(prof,dict):
                for surf in prof.values():
                    for n in surf.get("sampled_numbers",[]): add(slug,n)
    return prior

def fetch_profile(slug,exclude):
    owner,repo=slug.split("/"); rows=[]; seen=set(exclude); scanned=0
    for sort in ("updated","created"):
        for page in range(1,3):
            q=urllib.parse.quote(f"repo:{slug} is:issue is:closed")
            status,payload=gh_get(f"/search/issues?q={q}&per_page=100&page={page}&sort={sort}&order=desc")
            if status!=200 or not isinstance(payload,dict): break
            payload=payload.get("items",[])
            if not payload: break
            for raw in payload:
                scanned+=1
                if "pull_request" in raw or raw["number"] in seen: continue
                labels=[l["name"].lower() for l in raw.get("labels",[])]
                cat=mapped(labels)
                if not cat: continue
                seen.add(raw["number"])
                rows.append({"number":raw["number"],"title":raw["title"],
                  "body_excerpt":(raw.get("body") or "")[:1200],"category":cat,
                  "maintainer_labels":labels})
            time.sleep(2)
    profile=build_semantics_profile(slug,rows)
    profile["scanned_closed_issues"]=scanned
    profile["sampled"]=rows
    return profile

def fetch_holdout(slug,per_class,exclude):
    owner,repo=slug.split("/"); rows=[]; seen=set(exclude); taken={}
    for label,truth in QUERIES:
        if taken.get(truth,0)>=per_class: continue
        q=urllib.parse.quote(f'repo:{slug} is:issue is:closed label:"{label}"')
        status,payload=gh_get(f"/search/issues?q={q}&per_page=50&sort=updated&order=desc")
        if status!=200 or not isinstance(payload,dict): continue
        payload=payload.get("items",[])
        for raw in payload:
            if taken.get(truth,0)>=per_class: break
            if "pull_request" in raw or raw["number"] in seen: continue
            labels=[l["name"].lower() for l in raw.get("labels",[])]
            if mapped(labels)!=truth: continue
            seen.add(raw["number"]); taken[truth]=taken.get(truth,0)+1
            rows.append({"repo":slug,"truth":truth,"maintainer_labels":labels,
              "item":{"number":raw["number"],"kind":"issue","title":raw["title"],
                "body_excerpt":(raw.get("body") or "")[:1200],"labels":[],
                "author":"","created_at":raw.get("created_at",""),"comments":raw.get("comments",0)},
              "url":raw.get("html_url","")})
        time.sleep(2)
    return rows

def classify_entry(clf,entry,use_model):
    item=entry["item"]; started=time.time()
    if use_model:
        try:
            outcome=clf.classify(item=item,repo_slug=entry["repo"])
            votes={}
            for a in outcome.attempts:
                if a.get("stage")=="ensemble": votes=a.get("votes",{})
            return {"repo":entry["repo"],"number":item["number"],"url":entry["url"],
              "title":item["title"],"body_excerpt":item["body_excerpt"],"truth":entry["truth"],
              "maintainer_labels":entry["maintainer_labels"],
              "base_predicted":votes.get("base_category",outcome.report.category),
              "predicted":outcome.report.category,"seconds":outcome.seconds,
              "prompt_tokens":outcome.prompt_tokens,"completion_tokens":outcome.completion_tokens,
              "model":outcome.model,"attempts":outcome.attempts,"route":"model"}
        except Exception as exc:
            pass
    # Deterministic fallback, recorded, provider independent.
    base=signal_category(item,"v5")
    return {"repo":entry["repo"],"number":item["number"],"url":entry["url"],
      "title":item["title"],"body_excerpt":item["body_excerpt"],"truth":entry["truth"],
      "maintainer_labels":entry["maintainer_labels"],"base_predicted":base,
      "predicted":base,"seconds":round(time.time()-started,3),
      "prompt_tokens":0,"completion_tokens":0,"model":"deterministic-signal-v5",
      "attempts":[],"route":"deterministic_fallback"}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--per-class",type=int,default=3)
    p.add_argument("--concurrency",type=int,default=2); p.add_argument("--no-model",action="store_true")
    p.add_argument("--finalize-only",action="store_true"); p.add_argument("--out",default="runs/benchmark/proof-v7.json"); a=p.parse_args()
    prior=prior_numbers(); cache=ROOT/"runs/benchmark/taxonomy-profiles-v7.json"
    profiles=json.loads(cache.read_text()) if cache.exists() else {}
    for slug in REPOS:
        if slug not in profiles:
            profiles[slug]=fetch_profile(slug,prior.get(slug,set()))
            cache.write_text(json.dumps(profiles,indent=2))
        pr=profiles[slug]; print("profile",slug,"n",pr["n"],pr["counts"],"prior",pr["prior"],flush=True)
    dataset_path=ROOT/"runs/benchmark/dataset-holdout-v7.json"
    if dataset_path.exists(): entries=json.loads(dataset_path.read_text())
    else:
        entries=[]
        for slug in REPOS:
            exclude=set(prior.get(slug,set()))|set(profiles[slug]["sampled_numbers"])
            got=fetch_holdout(slug,a.per_class,exclude); print("holdout",slug,len(got),flush=True); entries+=got
        dataset_path.write_text(json.dumps(entries,indent=2))
    print("holdout total",len(entries),flush=True)
    clf=CalibratedEnsembleClassifier(provider="openrouter",model="openrouter/free",rubric="v6",max_tokens=2048,timeout=120,max_attempts=1)
    cp=ROOT/"runs/benchmark/checkpoint-holdout-v7.jsonl"; done={}
    if cp.exists():
        for line in cp.read_text().splitlines():
            if line.strip(): r=json.loads(line); done[(r["repo"],r["number"])]=r
    todo=[e for e in entries if (e["repo"],e["item"]["number"]) not in done]
    if todo and not a.finalize_only:
        with ThreadPoolExecutor(max_workers=a.concurrency) as pool:
            futs={pool.submit(classify_entry,clf,e,not a.no_model):e for e in todo}
            for fut in as_completed(futs):
                row=fut.result(); done[(row["repo"],row["number"])]=row
                with cp.open("a") as fh: fh.write(json.dumps(row)+"\n")
                print(row["repo"],row["number"],row["truth"],"->",row["predicted"],row["route"],flush=True)
    rows=[]
    promotions=[]
    for e in entries:
        r=dict(done[(e["repo"],e["item"]["number"])])
        item={"title":r["title"],"body_excerpt":r.get("body_excerpt","")}
        secondary=secondary_question_proposal(item,r["predicted"])
        primary,new_secondary,record=promote_v7(item,r["predicted"],secondary,profiles.get(r["repo"]))
        r["gated_predicted"]=r["predicted"]; r["predicted"]=primary
        r["secondary_category"]=new_secondary; r["secondary_question"]=secondary
        r["surface_cell"]=surface_cell(item); r["promotion"]=record
        if record: promotions.append({"repo":r["repo"],"number":r["number"],"truth":r["truth"],
          "from":record["from"],"to":"question","cell":record["cell"],
          "helped":primary==r["truth"] and r["gated_predicted"]!=r["truth"],
          "hurt":primary!=r["truth"] and r["gated_predicted"]==r["truth"]})
        rows.append(r)
    base_rows=[dict(r,predicted=r["base_predicted"]) for r in rows]
    gated_rows=[dict(r,predicted=r["gated_predicted"]) for r in rows]
    baseline=[{"truth":e["truth"],"predicted":heuristic_category(e["item"]),"seconds":0} for e in entries]
    q=[r for r in rows if r["truth"]=="question"]
    secondary_recall=round(sum(r["predicted"]=="question" or r.get("secondary_question")=="question" for r in q)/len(q),4) if q else None
    final=metrics(rows)
    decision={"question_recall_above_20":(final["per_category"]["question"]["recall"] or 0)>0.20,
      "accuracy_at_or_above_base":final["accuracy"]>=metrics(base_rows)["accuracy"],
      "docs_recall_above_40":(final["per_category"]["docs"]["recall"] or 0)>0.40,
      "bug_recall_at_or_above_50":(final["per_category"]["bug"]["recall"] or 0)>=0.50,
      "secondary_above_primary":secondary_recall is not None and secondary_recall>(final["per_category"]["question"]["recall"] or 0)}
    decision["v7_success"]=all(decision.values())
    holdout={"repos":REPOS,"n":len(rows),"base_vote":metrics(base_rows),
      "gated":metrics(gated_rows),"v7":final,"keyword_baseline":metrics(baseline),
      "secondary_question_recall":secondary_recall,"promotions":promotions,
      "errors":sum(r["predicted"]=="error" for r in rows),
      "routes":{route:sum(r.get("route")==route for r in rows) for route in ("model","deterministic_fallback")},
      "cost":modelled_cost(rows,0.15,0.60),"rows":rows}
    proof={"benchmark":"v7-repo-label-semantics","preregistration":"docs/BENCHMARK_V7_PREREGISTRATION.md",
      "profile_learned_from":"all labelled history conditional cells, disjoint from prior and holdout",
      "profiles":profiles,"holdout":holdout,"decision":decision}
    (ROOT/a.out).write_text(json.dumps(proof,indent=2))
    print("base",metrics(base_rows)["accuracy"],"v7",final["accuracy"],"question",final["per_category"]["question"],"secondary",secondary_recall,"promotions",len(promotions),"decision",decision,flush=True)
    return 0
if __name__=="__main__": raise SystemExit(main())
