#!/usr/bin/env python3
"""V11 two model ensemble benchmark, preregistered.

docs/BENCHMARK_V11_PREREGISTRATION.md was written before any v11
fetch or scoring. Gemini and Groq vote independently with the v5
calibrated rubric; disagreement goes to Gemini adjudication with
both votes and deterministic signal scores as context. Guarded v7
taxonomy promotion is scored as a separate layer. Errors count
wrong; no deterministic fallback hides a failed ensemble.
"""
from __future__ import annotations
import argparse, json, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/"scripts"))
import benchmark_v7 as v7
from repositter.benchmark import (ADJUDICATION_V5_INSTRUCTIONS,
  CALIBRATED_V5_INSTRUCTIONS, GroqClassifier, heuristic_category,
  metrics, signal_category, signal_scores)
from repositter.taxonomy import promote_v7, secondary_question_proposal, surface_cell

REPOS=["cli/cli","grafana/grafana","supabase/supabase",
  "huggingface/transformers","apache/airflow","getsentry/sentry",
  "Homebrew/brew","openai/openai-python"]

def assert_fresh():
    # Structural check: repo fields, repo lists, profile keys and
    # prior preregistration docs. A slug inside an issue body is a
    # mention, not a scored repository (amendment in preregistration).
    hits=[]
    def walk(node,path):
        if isinstance(node,dict):
            for key,value in node.items():
                if key in ("title","body_excerpt"): continue
                if key in REPOS: hits.append((path,key))
                if key=="repo" and value in REPOS: hits.append((path,value))
                walk(value,path)
        elif isinstance(node,list):
            for value in node:
                if value in REPOS: hits.append((path,value))
                walk(value,path)
    for path in sorted((ROOT/"runs/benchmark").glob("*")):
        if not path.is_file() or "v11" in path.name.lower(): continue
        if path.suffix==".json":
            try: walk(json.loads(path.read_text(errors="ignore")),str(path.relative_to(ROOT)))
            except Exception: pass
        elif path.suffix==".jsonl":
            for line in path.read_text(errors="ignore").splitlines():
                if line.strip():
                    try: walk(json.loads(line),str(path.relative_to(ROOT)))
                    except Exception: pass
    for path in sorted((ROOT/"docs").glob("BENCHMARK*.md")):
        if "V11" in path.name: continue
        text=path.read_text(errors="ignore")
        for slug in REPOS:
            if slug in text: hits.append((str(path.relative_to(ROOT)),slug))
    assert not hits, f"fresh repos found in prior artifacts: {hits}"
    return hits

def make_classifiers():
    kw=dict(max_tokens=384,max_attempts=2,retry_wait=5,timeout=45)
    return {
      "gemini":GroqClassifier(provider="gemini",model="gemini-3.5-flash-lite",
        instructions=CALIBRATED_V5_INSTRUCTIONS,**kw),
      "groq":GroqClassifier(provider="groq",model="openai/gpt-oss-120b",
        instructions=CALIBRATED_V5_INSTRUCTIONS,**kw),
      "adjudicator":GroqClassifier(provider="gemini",model="gemini-3.5-flash-lite",
        instructions=ADJUDICATION_V5_INSTRUCTIONS,**kw)}

def vote(clf,item,slug,context=""):
    try:
        out=clf.classify(item=item,repo_slug=slug,context=context)
        return {"category":out.report.category,"seconds":out.seconds,
          "prompt_tokens":out.prompt_tokens,"completion_tokens":out.completion_tokens,
          "model":out.model,"attempts":out.attempts,"error":None}
    except Exception as exc:
        return {"category":"error","seconds":0,"prompt_tokens":0,
          "completion_tokens":0,"model":getattr(clf,"model",""),
          "attempts":[],"error":f"{type(exc).__name__}: {str(exc)[:300]}"}

def classify_entry(clfs,entry):
    item=entry["item"]; slug=entry["repo"]; started=time.time()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs={name:pool.submit(vote,clfs[name],item,slug) for name in ("gemini","groq")}
        votes={name:f.result() for name,f in futs.items()}
    signal=signal_category(item,"v5"); scores=signal_scores(item,"v5")
    gem,groq=votes["gemini"]["category"],votes["groq"]["category"]
    adjudication=None
    if gem!="error" and gem==groq:
        ensemble=gem; route="models_agree"
    elif gem=="error" and groq=="error":
        ensemble="error"; route="both_models_error"
    elif gem=="error" or groq=="error":
        ensemble=groq if gem=="error" else gem; route="one_model_error"
    else:
        context=(f"First pass votes disagree: gemini={gem}, groq={groq}, "
          f"deterministic signals={signal}, signal scores={scores}. "
          "Decide from the issue itself; neither vote is ground truth.")
        adjudication=vote(clfs["adjudicator"],item,slug,context)
        ensemble=adjudication["category"]; route="adjudicated"
    tokens=sum(v["prompt_tokens"]+v["completion_tokens"] for v in votes.values())
    if adjudication: tokens+=adjudication["prompt_tokens"]+adjudication["completion_tokens"]
    return {"repo":slug,"number":item["number"],"url":entry["url"],
      "title":item["title"],"body_excerpt":item["body_excerpt"],
      "truth":entry["truth"],"maintainer_labels":entry["maintainer_labels"],
      "gemini_predicted":gem,"groq_predicted":groq,"signal_predicted":signal,
      "signal_scores":scores,"ensemble_predicted":ensemble,"route":route,
      "votes":votes,"adjudication":adjudication,
      "seconds":round(time.time()-started,3),"tokens":tokens}

def score(rows,key):
    return metrics([dict(r,predicted=r[key]) for r in rows])

def main():
    p=argparse.ArgumentParser(); p.add_argument("--per-class",type=int,default=3)
    p.add_argument("--concurrency",type=int,default=2); a=p.parse_args()
    assert_fresh()
    cache=ROOT/"runs/benchmark/taxonomy-profiles-v11.json"
    profiles=json.loads(cache.read_text()) if cache.exists() else {}
    for slug in REPOS:
        if slug not in profiles:
            profiles[slug]=v7.fetch_profile(slug,set())
            cache.write_text(json.dumps(profiles,indent=2))
        pr=profiles[slug]
        print("profile",slug,"n",pr["n"],pr["counts"],"scanned",pr.get("scanned_closed_issues"),flush=True)
    dataset_path=ROOT/"runs/benchmark/dataset-holdout-v11.json"
    if dataset_path.exists(): entries=json.loads(dataset_path.read_text())
    else:
        entries=[]
        for slug in REPOS:
            got=v7.fetch_holdout(slug,a.per_class,set(profiles[slug]["sampled_numbers"]))
            print("holdout",slug,len(got),flush=True); entries+=got
        dataset_path.write_text(json.dumps(entries,indent=2))
    print("holdout total",len(entries),flush=True)
    cp=ROOT/"runs/benchmark/checkpoint-holdout-v11.jsonl"; done={}
    if cp.exists():
        for line in cp.read_text().splitlines():
            if line.strip(): r=json.loads(line); done[(r["repo"],r["number"])]=r
    todo=[e for e in entries if (e["repo"],e["item"]["number"]) not in done]
    if todo:
        clfs=make_classifiers()
        with ThreadPoolExecutor(max_workers=a.concurrency) as pool:
            futs={pool.submit(classify_entry,clfs,e):e for e in todo}
            for fut in as_completed(futs):
                row=fut.result(); done[(row["repo"],row["number"])]=row
                with cp.open("a") as fh: fh.write(json.dumps(row)+"\n")
                print(row["repo"],row["number"],row["truth"],"gem",row["gemini_predicted"],
                  "groq",row["groq_predicted"],"ens",row["ensemble_predicted"],row["route"],flush=True)
    rows=[]; promotions=[]
    for e in entries:
        r=dict(done[(e["repo"],e["item"]["number"])])
        item={"title":r["title"],"body_excerpt":r.get("body_excerpt","")}
        base=r["ensemble_predicted"]
        if base=="error":
            primary,secondary,record="error",None,None
        else:
            secondary=secondary_question_proposal(item,base,docs_guard=True)
            primary,new_secondary,record=promote_v7(item,base,secondary,
              profiles.get(r["repo"]),docs_guard=True)
            secondary=new_secondary if record else secondary
        r["predicted"]=primary; r["secondary_question"]=secondary
        r["surface_cell"]=surface_cell(item); r["promotion"]=record
        if record: promotions.append({"repo":r["repo"],"number":r["number"],
          "truth":r["truth"],"from":record["from"],"to":"question",
          "cell":record["cell"],"helped":primary==r["truth"] and base!=r["truth"],
          "hurt":primary!=r["truth"] and base==r["truth"]})
        rows.append(r)
    final=score(rows,"predicted"); ensemble=score(rows,"ensemble_predicted")
    gemini=score(rows,"gemini_predicted"); groq=score(rows,"groq_predicted")
    signal=score(rows,"signal_predicted")
    keyword=metrics([{"truth":e["truth"],"predicted":heuristic_category(e["item"]),"seconds":0} for e in entries])
    q=[r for r in rows if r["truth"]=="question"]
    secondary_recall=round(sum(r["predicted"]=="question" or r.get("secondary_question")=="question" for r in q)/len(q),4) if q else None
    def recall(m,cat): return m["per_category"][cat]["recall"]
    def support(cat): return final["per_category"][cat]["support"]
    errors=sum(r["predicted"]=="error" for r in rows)
    decision={
      "accuracy_5pts_above_signal":final["accuracy"]>=signal["accuracy"]+0.05,
      "accuracy_at_or_above_best_single":final["accuracy"]>=max(gemini["accuracy"],groq["accuracy"]),
      "docs_recall_at_least_60":None if support("docs")<4 else (recall(final,"docs") or 0)>=0.60,
      "question_recall_at_least_40":None if support("question")<4 else (recall(final,"question") or 0)>=0.40,
      "bug_recall_at_least_50":None if support("bug")<4 else (recall(final,"bug") or 0)>=0.50,
      "feature_recall_at_least_50":None if support("feature")<4 else (recall(final,"feature") or 0)>=0.50,
      "error_rows_at_most_10pct":errors<=0.10*len(rows) if rows else False}
    decision["v11_success"]=all(v for v in decision.values() if v is not None)
    proof={"benchmark":"v11-model-ensemble",
      "preregistration":"docs/BENCHMARK_V11_PREREGISTRATION.md",
      "route":"gemini gemini-3.5-flash-lite plus groq openai/gpt-oss-120b v5 rubric, gemini adjudication on disagreement, guarded v7 taxonomy layer",
      "fresh_repos":REPOS,"prior_artifact_slug_hits":[],"profiles":profiles,
      "holdout":{"repos":REPOS,"n":len(rows),
        "yield_by_repo":{slug:sum(r["repo"]==slug for r in rows) for slug in REPOS},
        "gemini":gemini,"groq":groq,"signal":signal,"ensemble":ensemble,
        "ensemble_plus_taxonomy":final,"keyword_baseline":keyword,
        "secondary_question_recall":secondary_recall,"promotions":promotions,
        "errors":errors,"routes":{route:sum(r["route"]==route for r in rows)
          for route in ("models_agree","adjudicated","one_model_error","both_models_error")},
        "rows":rows},
      "decision":decision,
      "verdict":"success" if decision["v11_success"] else "negative_or_mixed"}
    out=ROOT/"runs/benchmark/proof-v11.json"; out.write_text(json.dumps(proof,indent=2))
    print("n",len(rows),"gemini",gemini["accuracy"],"groq",groq["accuracy"],
      "signal",signal["accuracy"],"ensemble",ensemble["accuracy"],
      "final",final["accuracy"],"errors",errors,"decision",decision,flush=True)
    print("final per category",final["per_category"],flush=True)
    return 0
if __name__=="__main__": raise SystemExit(main())
