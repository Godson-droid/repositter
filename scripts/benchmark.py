#!/usr/bin/env python3
"""Run the labelled benchmark and the multi repo scan.

Example:
  python scripts/benchmark.py --labelled openminion/openminion \
    --repos openminion/openminion cortensor/community-projects Godson-droid/repositter \
    --per-class 6 --out runs/benchmark/proof.json
Labels are stripped before classification. Rates default to a modelled
paid equivalent and are recorded in the proof; override with flags.
"""
from __future__ import annotations
import argparse, json, sys, time, urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from repositter import github_api
from repositter.benchmark import CalibratedEnsembleClassifier, GroqClassifier, heuristic_category, metrics, modelled_cost, LABEL_TO_CATEGORY, LABEL_QUERIES

def fetch_labelled(slug, per_class):
    owner,repo=slug.split("/"); rows=[]; seen=set()
    taken_by={}
    for label,truth in LABEL_QUERIES:
        status,payload=github_api._request("GET",f"/repos/{owner}/{repo}/issues?state=closed&labels={urllib.parse.quote(label)}&per_page=30&sort=updated&direction=desc")
        if status!=200 or not isinstance(payload,list): continue
        taken=taken_by.get(truth,0)
        for raw in payload:
            if taken>=per_class: break
            if "pull_request" in raw or raw["number"] in seen: continue
            labels=[l["name"].lower() for l in raw.get("labels",[])]
            mapped={LABEL_TO_CATEGORY[l] for l in labels if l in LABEL_TO_CATEGORY}
            if mapped!={truth}: continue  # unambiguous ground truth only
            seen.add(raw["number"]); taken+=1; taken_by[truth]=taken
            rows.append({"repo":slug,"truth":truth,"maintainer_labels":labels,
              "item":{"number":raw["number"],"kind":"issue","title":raw["title"],"body_excerpt":(raw.get("body") or "")[:1200],"labels":[],"author":"","created_at":raw.get("created_at",""),"comments":raw.get("comments",0)},
              "url":raw.get("html_url","")})
    return rows

def multi_repo(repos,limit=25):
    out=[]
    for slug in repos:
        owner,repo=slug.split("/"); started=time.time()
        try:
            items=github_api.list_open_items(owner,repo,limit=limit)
            kinds={}
            for i in items: kinds[i["kind"]]=kinds.get(i["kind"],0)+1
            out.append({"repo":slug,"ok":True,"seconds":round(time.time()-started,3),"fetched":len(items),"kinds":kinds,"newest":items[0]["number"] if items else None})
        except Exception as exc:
            out.append({"repo":slug,"ok":False,"seconds":round(time.time()-started,3),"error":str(exc)[:200]})
    return out

def main():
    p=argparse.ArgumentParser(); p.add_argument("--labelled",nargs="+",default=["pytest-dev/pytest","pallets/flask","psf/requests"])
    p.add_argument("--repos",nargs="+",default=["openminion/openminion","cortensor/community-projects","Godson-droid/repositter"])
    p.add_argument("--per-class",type=int,default=6); p.add_argument("--out",default="runs/benchmark/proof.json")
    p.add_argument("--input-rate",type=float,default=0.15); p.add_argument("--output-rate",type=float,default=0.60)
    p.add_argument("--dataset",help="frozen dataset JSON with bodies; skips live fetch")
    p.add_argument("--frozen-manifest",help="manifest JSON marking the frozen subset to score separately")
    p.add_argument("--classifier",choices=["plain","calibrated-ensemble"],default="plain"); p.add_argument("--provider",choices=["groq","gemini","openrouter"],default="groq"); p.add_argument("--model")
    p.add_argument("--sleep",type=float,default=6); p.add_argument("--rubric",choices=["v1","v2","v3"],default="v2"); p.add_argument("--checkpoint",help="JSONL checkpoint; completed rows resume, never reclassified")
    a=p.parse_args()
    dataset=json.loads((ROOT/a.dataset).read_text()) if a.dataset else [row for slug in a.labelled for row in fetch_labelled(slug,a.per_class)]
    clf=CalibratedEnsembleClassifier(provider=a.provider,model=a.model,rubric=a.rubric) if a.classifier=="calibrated-ensemble" else GroqClassifier(provider=a.provider,model=a.model); rows=[]; baseline=[]
    done={}
    if a.checkpoint and (ROOT/a.checkpoint).exists():
        for line in (ROOT/a.checkpoint).read_text().splitlines():
            if line.strip():
                r=json.loads(line); done[(r["repo"],r["number"])]=r
    for entry in dataset:
        key=(entry["repo"],entry["item"]["number"])
        if key in done and done[key].get("predicted")!="error":
            started=time.time(); pred=heuristic_category(entry["item"])
            baseline.append({"truth":entry["truth"],"predicted":pred,"seconds":round(time.time()-started,4)})
            rows.append(done[key]); print("resume",key,rows[-1]["predicted"],flush=True); continue
        started=time.time(); pred=heuristic_category(entry["item"])
        baseline.append({"truth":entry["truth"],"predicted":pred,"seconds":round(time.time()-started,4)})
        try:
            outcome=clf.classify(item=entry["item"],repo_slug=entry["repo"])
            rows.append({"repo":entry["repo"],"number":entry["item"]["number"],"url":entry["url"],"title":entry["item"]["title"],"truth":entry["truth"],"maintainer_labels":entry["maintainer_labels"],"predicted":outcome.report.category,"priority":outcome.report.priority,"suggested_labels":outcome.report.suggested_labels,"seconds":outcome.seconds,"prompt_tokens":outcome.prompt_tokens,"completion_tokens":outcome.completion_tokens,"model":outcome.model,"attempts":outcome.attempts})
        except Exception as exc:
            rows.append({"repo":entry["repo"],"number":entry["item"]["number"],"truth":entry["truth"],"predicted":"error","seconds":0,"error":str(exc)[:200]})
        if a.checkpoint and rows[-1].get("predicted")!="error":
            cp=ROOT/a.checkpoint; cp.parent.mkdir(parents=True,exist_ok=True)
            with cp.open("a") as fh: fh.write(json.dumps(rows[-1])+"\n")
        time.sleep(a.sleep)
        print(rows[-1]["number"],entry["truth"],"->",rows[-1]["predicted"],rows[-1]["seconds"],"s",flush=True)
    frozen_keys=set()
    if a.frozen_manifest:
        frozen_keys={(r["repo"],r["number"]) for r in json.loads((ROOT/a.frozen_manifest).read_text())}
    frozen_rows=[r for r in rows if (r["repo"],r["number"]) in frozen_keys]
    frozen_base=[b for b,r in zip(baseline,rows) if (r["repo"],r["number"]) in frozen_keys]
    proof={"benchmark":"labelled-issues","classifier":a.classifier,"rubric":a.rubric,"provider":a.provider,"model_name":a.model,"labelled_repo":a.labelled,"labels_stripped_before_classify":True,
      "dataset":{"n":len(dataset),"source":a.dataset or "live fetch","frozen_subset_n":len(frozen_rows),
                 "selection":"closed issues, single unambiguous maintainer category label, labels stripped, errors counted wrong, no rows dropped"},
      "frozen_subset":{"model":metrics(frozen_rows),"keyword_baseline":metrics(frozen_base),
                       "cost":modelled_cost(frozen_rows,a.input_rate,a.output_rate)} if frozen_rows else None,
      "ground_truth":"single unambiguous maintainer category label on a closed issue",
      "model":metrics(rows),"keyword_baseline":metrics(baseline),
      "cost":modelled_cost(rows,a.input_rate,a.output_rate),"rows":rows,
      "multi_repo_scan":multi_repo(a.repos)}
    proof["ok"]=proof["model"]["n"]>0 and all(r["ok"] for r in proof["multi_repo_scan"])
    out=ROOT/a.out; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(proof,indent=2))
    print(json.dumps({k:proof[k] for k in ("model","keyword_baseline","cost","multi_repo_scan","ok")},indent=2))
    return 0 if proof["ok"] else 1
if __name__=="__main__": raise SystemExit(main())
