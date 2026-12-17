#!/usr/bin/env python3
"""V5 docs/question weak spots benchmark, preregistered.

Larger disjoint surface taxonomy profiles, question intent gate,
selective adjudication for latency, fresh larger holdout in new
repositories. See docs/BENCHMARK_V5_PREREGISTRATION.md.
"""
from __future__ import annotations
import argparse, json, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from repositter import github_api
from repositter.benchmark import (CalibratedEnsembleClassifier, heuristic_category,
  metrics, modelled_cost, secondary_category, signal_scores, intent_gate,
  LABEL_TO_CATEGORY_V5, LABEL_QUERIES_V5)
from repositter.taxonomy import (build_surface_profile, promote_v5,
  DOCS_SURFACE, QUESTION_SURFACE)

HOLDOUT_REPOS=["pydantic/pydantic","sqlalchemy/sqlalchemy","Textualize/rich",
               "python/mypy","numpy/numpy","pandas-dev/pandas"]

def gh_get(path):
    for attempt in range(4):
        try:
            status,payload=github_api._request("GET",path)
        except Exception:
            if attempt==3: raise
            time.sleep(5*(attempt+1)); continue
        if status!=403 or attempt==3: return status,payload
        time.sleep(30)

def mapped_category(labels):
    mapped={LABEL_TO_CATEGORY_V5[l] for l in labels if l in LABEL_TO_CATEGORY_V5}
    return mapped.pop() if len(mapped)==1 else None

def prior_numbers():
    """Every number scored or profile sampled before v5, per repo."""
    prior={}
    def add(repo,num): prior.setdefault(repo,set()).add(num)
    dataset=json.loads((ROOT/"runs/benchmark/dataset-expanded90.json").read_text())
    for e in dataset: add(e["repo"],e["item"]["number"])
    v4=json.loads((ROOT/"runs/benchmark/proof-v4.json").read_text())
    for slug,pr in v4.get("profiles",{}).items():
        for num in pr.get("sampled_numbers",[]): add(slug,num)
    holdout=v4.get("holdout") or {}
    for r in holdout.get("rows",[]): add(r["repo"],r["number"])
    return prior

def fetch_profiles(slug,exclude):
    owner,repo=slug.split("/")
    docs_rows=[]; question_rows=[]; seen=set(exclude); scanned=0
    for page in range(1,11):
        if len(docs_rows)>=50 and len(question_rows)>=50: break
        status,payload=gh_get(
          f"/repos/{owner}/{repo}/issues?state=closed&per_page=100&page={page}&sort=updated&direction=desc")
        if status!=200 or not isinstance(payload,list):
            raise RuntimeError(f"profile scan {slug} page {page}: {status}")
        if not payload: break
        for raw in payload:
            scanned+=1
            if "pull_request" in raw or raw["number"] in seen: continue
            labels=[l["name"].lower() for l in raw.get("labels",[])]
            cat=mapped_category(labels)
            if not cat: continue
            text=raw["title"]+" "+(raw.get("body") or "")[:1200]
            row={"number":raw["number"],"title":raw["title"],"category":cat,
                 "maintainer_labels":labels}
            used=False
            if len(docs_rows)<50 and DOCS_SURFACE.search(text):
                docs_rows.append(row); used=True
            if len(question_rows)<50 and QUESTION_SURFACE.search(raw["title"]):
                question_rows.append(row); used=True
            if used: seen.add(raw["number"])
        time.sleep(1)
    profiles={
      "docs_surface":build_surface_profile(slug,"docs_surface",docs_rows),
      "question_surface":build_surface_profile(slug,"question_surface",question_rows)}
    for pr in profiles.values():
        pr["scanned_closed_issues"]=scanned
        pr["excluded_prior_numbers"]=sorted(exclude)
    profiles["docs_surface"]["sampled"]=docs_rows
    profiles["question_surface"]["sampled"]=question_rows
    return profiles

def fetch_holdout(slug,per_class,exclude):
    owner,repo=slug.split("/"); rows=[]; seen=set(exclude); taken_by={}
    for label,truth in LABEL_QUERIES_V5:
        if taken_by.get(truth,0)>=per_class: continue
        status,payload=gh_get(
          f"/repos/{owner}/{repo}/issues?state=closed&labels={urllib.parse.quote(label)}&per_page=50&sort=updated&direction=desc")
        if status!=200 or not isinstance(payload,list): continue
        taken=taken_by.get(truth,0)
        for raw in payload:
            if taken>=per_class: break
            if "pull_request" in raw or raw["number"] in seen: continue
            labels=[l["name"].lower() for l in raw.get("labels",[])]
            if mapped_category(labels)!=truth: continue
            seen.add(raw["number"]); taken+=1; taken_by[truth]=taken
            rows.append({"repo":slug,"truth":truth,"maintainer_labels":labels,
              "item":{"number":raw["number"],"kind":"issue","title":raw["title"],
                "body_excerpt":(raw.get("body") or "")[:1200],"labels":[],
                "author":"","created_at":raw.get("created_at",""),
                "comments":raw.get("comments",0)},
              "url":raw.get("html_url","")})
        time.sleep(0.5)
    return rows

def classify_entry(clf,entry):
    try:
        outcome=clf.classify(item=entry["item"],repo_slug=entry["repo"])
        votes={}
        for a in outcome.attempts:
            if a.get("stage")=="ensemble": votes=a.get("votes",{})
        return {"repo":entry["repo"],"number":entry["item"]["number"],
          "url":entry["url"],"title":entry["item"]["title"],
          "body_excerpt":entry["item"]["body_excerpt"],
          "truth":entry["truth"],"maintainer_labels":entry["maintainer_labels"],
          "base_predicted":votes.get("base_category",outcome.report.category),
          "predicted":outcome.report.category,"priority":outcome.report.priority,
          "seconds":outcome.seconds,"prompt_tokens":outcome.prompt_tokens,
          "completion_tokens":outcome.completion_tokens,"model":outcome.model,
          "attempts":outcome.attempts}
    except Exception as exc:
        return {"repo":entry["repo"],"number":entry["item"]["number"],
          "url":entry["url"],"title":entry["item"]["title"],
          "body_excerpt":entry["item"]["body_excerpt"],
          "truth":entry["truth"],"maintainer_labels":entry["maintainer_labels"],
          "base_predicted":"error","predicted":"error","seconds":0,
          "error":str(exc)[:200]}

def apply_promotion(rows,profiles_by_repo):
    out=[]; promotions=[]
    for r in rows:
        item={"title":r["title"],"body_excerpt":r.get("body_excerpt","")}
        secondary=secondary_category(item,r["predicted"]) if r["predicted"]!="error" else None
        scores=signal_scores(item,"v5")
        started=time.time()
        primary,new_secondary,record=promote_v5(item,r["predicted"],secondary,
          profiles_by_repo.get(r["repo"]),question_intent=scores["question"]>=3)
        row=dict(r); row["gated_predicted"]=r["predicted"]
        row["predicted"]=primary; row["secondary_category"]=new_secondary
        row["promotion"]=record; row["promotion_seconds"]=round(time.time()-started,6)
        row["signal_scores_v5"]=scores
        if record:
            promotions.append({"repo":r["repo"],"number":r["number"],
              "truth":r["truth"],"from":record["from"],"to":record["to"],
              "surface":record["surface"],
              "helped":primary==r["truth"] and row["gated_predicted"]!=r["truth"],
              "hurt":primary!=r["truth"] and row["gated_predicted"]==r["truth"]})
        out.append(row)
    return out,promotions

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--per-class",type=int,default=4)
    p.add_argument("--concurrency",type=int,default=3)
    p.add_argument("--out",default="runs/benchmark/proof-v5.json")
    p.add_argument("--checkpoint",default="runs/benchmark/checkpoint-holdout-v5.jsonl")
    a=p.parse_args()
    prior=prior_numbers()
    cache=ROOT/"runs/benchmark/taxonomy-profiles-v5.json"
    profiles=json.loads(cache.read_text()) if cache.exists() else {}
    for slug in HOLDOUT_REPOS:
        if slug not in profiles:
            profiles[slug]=fetch_profiles(slug,prior.get(slug,set()))
            cache.write_text(json.dumps(profiles,indent=2))
        for surface,pr in profiles[slug].items():
            print("profile",slug,surface,"n",pr["n"],pr["counts"],flush=True)
    entries=[]
    dataset_path=ROOT/"runs/benchmark/dataset-holdout-v5.json"
    if dataset_path.exists():
        entries=json.loads(dataset_path.read_text())
    else:
        for slug in HOLDOUT_REPOS:
            exclude=set(prior.get(slug,set()))
            for pr in profiles[slug].values():
                exclude.update(pr["sampled_numbers"])
            got=fetch_holdout(slug,a.per_class,exclude)
            print("holdout",slug,len(got),flush=True); entries+=got
        dataset_path.write_text(json.dumps(entries,indent=2))
    print("holdout total",len(entries),flush=True)
    clf=CalibratedEnsembleClassifier(provider="gemini",
          model="gemini-3.5-flash-lite",rubric="v5")
    done={}
    cp=ROOT/a.checkpoint
    if cp.exists():
        for line in cp.read_text().splitlines():
            if line.strip():
                r=json.loads(line); done[(r["repo"],r["number"])]=r
    todo=[e for e in entries if (e["repo"],e["item"]["number"]) not in done
          or done[(e["repo"],e["item"]["number"])].get("predicted")=="error"]
    started=time.time()
    if todo:
        with ThreadPoolExecutor(max_workers=a.concurrency) as pool:
            futures={pool.submit(classify_entry,clf,e):e for e in todo}
            for fut in as_completed(futures):
                row=fut.result(); done[(row["repo"],row["number"])]=row
                if row.get("predicted")!="error":
                    with cp.open("a") as fh: fh.write(json.dumps(row)+"\n")
                print(row["repo"],row["number"],row["truth"],"base",
                      row["base_predicted"],"->",row["predicted"],
                      row["seconds"],"s",flush=True)
    wall=round(time.time()-started,3)
    rows=[done[(e["repo"],e["item"]["number"])] for e in entries]
    baseline=[{"truth":e["truth"],"predicted":heuristic_category(e["item"]),"seconds":0}
              for e in entries]
    base_rows=[dict(r,predicted=r["base_predicted"]) for r in rows]
    promoted,promotions=apply_promotion(rows,profiles)
    gated_metrics=metrics(rows); final_metrics=metrics(promoted)
    decision={
      "accuracy_at_or_above_base":final_metrics["accuracy"]>=metrics(base_rows)["accuracy"],
      "docs_recall_above_40":(final_metrics["per_category"]["docs"]["recall"] or 0)>0.40,
      "question_recall_above_20":(final_metrics["per_category"]["question"]["recall"] or 0)>0.20,
      "mean_latency_below_v4":final_metrics["latency_seconds"]["mean"]<25.739,
      "p95_latency_below_v4":final_metrics["latency_seconds"]["p95"]<93.224}
    decision["v5_default"]=all(decision.values())
    holdout={"repos":HOLDOUT_REPOS,"n":len(rows),
      "base_vote":metrics(base_rows),"gated":gated_metrics,"v5":final_metrics,
      "keyword_baseline":metrics(baseline),"promotions":promotions,
      "adjudicated_rows":sum(1 for r in rows for at in r.get("attempts",[])
                             if at.get("stage")=="ensemble" and at.get("adjudicated")),
      "errors":sum(1 for r in rows if r["predicted"]=="error"),
      "wall_seconds_classify":wall,"concurrency":a.concurrency,
      "cost":modelled_cost(rows,0.15,0.60),"rows":promoted}
    print("base",holdout["base_vote"]["accuracy"],"gated",gated_metrics["accuracy"],
          "v5",final_metrics["accuracy"],"promotions",len(promotions),
          "decision",decision,flush=True)
    proof={"benchmark":"v5-docs-question-intent",
      "preregistration":"docs/BENCHMARK_V5_PREREGISTRATION.md",
      "profile_learned_from":"recent closed issue surface scan, disjoint from prior scored and profile numbers and from holdout",
      "profiles":profiles,"holdout":holdout,"decision":decision}
    (ROOT/a.out).write_text(json.dumps(proof,indent=2))
    print("wrote",a.out)
    return 0
if __name__=="__main__": raise SystemExit(main())
