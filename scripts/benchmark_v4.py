#!/usr/bin/env python3
"""V4 repo taxonomy profile benchmark, preregistered.

Profile learned from closed Docs titled issues disjoint from scored
items. Frozen 90 scored by applying promotion to v2 proof predictions.
Fresh holdout in new repositories classified with v2 ensemble, then
the same promotion rule. See docs/BENCHMARK_V4_PREREGISTRATION.md.
"""
from __future__ import annotations
import argparse, json, sys, time, urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from repositter import github_api
from repositter.benchmark import (CalibratedEnsembleClassifier, heuristic_category,
  metrics, modelled_cost, secondary_category, LABEL_TO_CATEGORY, LABEL_QUERIES)
from repositter.taxonomy import build_profile, promote, DOCS_TITLE

FROZEN_REPOS=["pytest-dev/pytest","pallets/flask","psf/requests","vercel/next.js"]
HOLDOUT_REPOS=["fastapi/fastapi","encode/httpx","sveltejs/svelte","vuejs/core"]

def mapped_category(labels):
    mapped={LABEL_TO_CATEGORY[l] for l in labels if l in LABEL_TO_CATEGORY}
    return mapped.pop() if len(mapped)==1 else None

def fetch_profile(slug,exclude):
    q=urllib.parse.quote(f"repo:{slug} is:issue is:closed Docs in:title")
    sampled=[]; seen=set()
    for page in range(1,11):
        for attempt in range(3):
            status,payload=github_api._request("GET",
              f"/search/issues?q={q}&per_page=100&page={page}&sort=updated&order=desc")
            if status!=403: break
            time.sleep(60)
        time.sleep(2.5)
        if status!=200 or not isinstance(payload,dict):
            raise RuntimeError(f"profile fetch {slug} page {page}: {status}")
        for raw in payload.get("items",[]):
            if len(sampled)>=100: break
            num=raw["number"]
            if num in exclude or num in seen: continue
            if not DOCS_TITLE.search(raw["title"]): continue
            labels=[l["name"].lower() for l in raw.get("labels",[])]
            cat=mapped_category(labels)
            if not cat: continue
            seen.add(num)
            sampled.append({"number":num,"title":raw["title"],"category":cat,
                            "maintainer_labels":labels})
        if len(sampled)>=100 or len(payload.get("items",[]))<100: break
    profile=build_profile(slug,sampled)
    profile["sampled"]=sampled
    profile["excluded_numbers"]=sorted(exclude)
    return profile

def fetch_holdout(slug,per_class,exclude):
    owner,repo=slug.split("/"); rows=[]; seen=set(exclude); taken_by={}
    for label,truth in LABEL_QUERIES:
        status,payload=github_api._request("GET",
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
    return rows

def apply_promotion(rows,profiles):
    out=[]; promotions=[]
    for r in rows:
        item={"title":r["title"]}
        secondary=secondary_category(item,r["predicted"]) if r["predicted"]!="error" else None
        started=time.time()
        primary,new_secondary,record=promote(item,r["predicted"],secondary,
                                             profiles.get(r["repo"]))
        added=round(time.time()-started,6)
        row=dict(r); row["base_predicted"]=r["predicted"]
        row["predicted"]=primary; row["secondary_category"]=new_secondary
        row["promotion"]=record; row["promotion_seconds"]=added
        if record:
            promotions.append({"repo":r["repo"],"number":r["number"],
              "truth":r["truth"],"from":record["from"],"to":record["to"],
              "helped":primary==r["truth"] and r["predicted"]!=r["truth"],
              "hurt":primary!=r["truth"] and r["predicted"]==r["truth"]})
        out.append(row)
    return out,promotions

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--holdout",action="store_true",help="also fetch and classify fresh holdout")
    p.add_argument("--per-class",type=int,default=5)
    p.add_argument("--sleep",type=float,default=2)
    p.add_argument("--out",default="runs/benchmark/proof-v4.json")
    p.add_argument("--checkpoint",default="runs/benchmark/checkpoint-holdout-v4.jsonl")
    a=p.parse_args()
    dataset=json.loads((ROOT/"runs/benchmark/dataset-expanded90.json").read_text())
    frozen_numbers={}
    for e in dataset: frozen_numbers.setdefault(e["repo"],set()).add(e["item"]["number"])
    cache=ROOT/"runs/benchmark/taxonomy-profiles-v4.json"
    profiles=json.loads(cache.read_text()) if cache.exists() else {}
    for slug in FROZEN_REPOS+HOLDOUT_REPOS:
        if slug not in profiles:
            profiles[slug]=fetch_profile(slug,frozen_numbers.get(slug,set()))
            cache.write_text(json.dumps(profiles,indent=2))
        pr=profiles[slug]
        print("profile",slug,"n",pr["n"],pr["counts"],
              "feature_rate",pr["feature_rate"],"wilson",pr["feature_wilson_lower"],
              "docs_rate",pr["docs_rate"],"wilson",pr["docs_wilson_lower"],flush=True)
    # Frozen 90: v2 predictions, promotion layer only.
    v2=json.loads((ROOT/"runs/benchmark/proof-expanded90-v2.json").read_text())
    recent={slug:build_profile(slug,pr["sampled"][:25]) for slug,pr in profiles.items()}
    for slug,pr in recent.items():
        print("recent25",slug,"n",pr["n"],pr["counts"],"feature_rate",pr["feature_rate"],
              "wilson",pr["feature_wilson_lower"],"docs_rate",pr["docs_rate"],
              "wilson",pr["docs_wilson_lower"],flush=True)
    full_rows,full_promotions=apply_promotion(v2["rows"],profiles)
    frozen_rows,promotions=apply_promotion(v2["rows"],recent)
    frozen={"base_v2":metrics(v2["rows"]),"v4":metrics(frozen_rows),
            "v4_full_sample":{"metrics":metrics(full_rows),"promotions":full_promotions},
            "promotions":promotions,"rows":frozen_rows}
    print("frozen base",frozen["base_v2"]["accuracy"],"v4",frozen["v4"]["accuracy"],
          "promotions",len(promotions),flush=True)
    holdout=None
    if a.holdout:
        entries=[]
        for slug in HOLDOUT_REPOS:
            exclude=set(profiles[slug]["sampled_numbers"])
            got=fetch_holdout(slug,a.per_class,exclude)
            print("holdout",slug,len(got),flush=True); entries+=got
        (ROOT/"runs/benchmark/dataset-holdout-v4.json").write_text(json.dumps(entries,indent=2))
        clf=CalibratedEnsembleClassifier(provider="gemini",
              model="gemini-3.5-flash-lite",rubric="v2")
        done={}
        cp=ROOT/a.checkpoint
        if cp.exists():
            for line in cp.read_text().splitlines():
                if line.strip():
                    r=json.loads(line); done[(r["repo"],r["number"])]=r
        rows=[]; baseline=[]
        for entry in entries:
            key=(entry["repo"],entry["item"]["number"])
            baseline.append({"truth":entry["truth"],
              "predicted":heuristic_category(entry["item"]),"seconds":0})
            if key in done and done[key].get("predicted")!="error":
                rows.append(done[key]); print("resume",key,flush=True); continue
            try:
                outcome=clf.classify(item=entry["item"],repo_slug=entry["repo"])
                rows.append({"repo":entry["repo"],"number":entry["item"]["number"],
                  "url":entry["url"],"title":entry["item"]["title"],
                  "truth":entry["truth"],"maintainer_labels":entry["maintainer_labels"],
                  "predicted":outcome.report.category,"priority":outcome.report.priority,
                  "seconds":outcome.seconds,"prompt_tokens":outcome.prompt_tokens,
                  "completion_tokens":outcome.completion_tokens,"model":outcome.model,
                  "attempts":outcome.attempts})
            except Exception as exc:
                rows.append({"repo":entry["repo"],"number":entry["item"]["number"],
                  "title":entry["item"]["title"],"truth":entry["truth"],
                  "predicted":"error","seconds":0,"error":str(exc)[:200]})
            if rows[-1].get("predicted")!="error":
                with cp.open("a") as fh: fh.write(json.dumps(rows[-1])+"\n")
            print(rows[-1]["repo"],rows[-1]["number"],entry["truth"],"->",
                  rows[-1]["predicted"],rows[-1]["seconds"],"s",flush=True)
            time.sleep(a.sleep)
        promoted,hpromotions=apply_promotion(rows,recent)
        holdout={"repos":HOLDOUT_REPOS,"n":len(rows),
          "base_v2":metrics(rows),"v4":metrics(promoted),
          "keyword_baseline":metrics(baseline),"promotions":hpromotions,
          "cost":modelled_cost(rows,0.15,0.60),"rows":promoted}
        print("holdout base",holdout["base_v2"]["accuracy"],
              "v4",holdout["v4"]["accuracy"],"promotions",len(hpromotions),flush=True)
    proof={"benchmark":"v4-repo-taxonomy-profile",
      "preregistration":"docs/BENCHMARK_V4_PREREGISTRATION.md",
      "profile_learned_from":"closed Docs titled maintainer label history, disjoint from scored items",
      "profiles":profiles,"recent25_profiles":recent,"frozen90":frozen,"holdout":holdout}
    out=ROOT/a.out; out.write_text(json.dumps(proof,indent=2))
    print("wrote",a.out)
    return 0
if __name__=="__main__": raise SystemExit(main())
