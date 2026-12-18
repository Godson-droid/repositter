#!/usr/bin/env python3
"""V9 learned profile classifier benchmark, preregistered.

docs/BENCHMARK_V9_PREREGISTRATION.md was written before any v9
fetch or scoring. The deterministic hand signal base vote is
replaced by a multinomial naive Bayes classifier learned from
maintainer labelled profile history disjoint from the holdout;
the secondary question proposal and guarded v7 promotion layer
are unchanged. No model call is made, so no provider cap can
distort accuracy or latency. Publish regardless, locally only.
"""
from __future__ import annotations
import argparse, collections, json, math, re, sys, time, urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/"scripts"))
import benchmark_v7 as v7
from repositter import github_api
from repositter.benchmark import heuristic_category, metrics, signal_category
from repositter.taxonomy import (build_semantics_profile, promote_v7,
  secondary_question_proposal, surface_cell)

REPOS=["babel/babel","prettier/prettier","vitejs/vite",
  "tailwindlabs/tailwindcss","microsoft/vscode","kubernetes/kubernetes",
  "rails/rails","laravel/framework"]
CATEGORIES=["bug","feature","docs","question"]
# Fixed generic label query order, preregistered; at most three
# labels per category, stopping when the quota fills.
LABEL_QUERIES=[("bug","bug"),("kind/bug","bug"),("type: bug","bug"),
  ("enhancement","feature"),("feature","feature"),
  ("kind/enhancement","feature"),("documentation","docs"),
  ("docs","docs"),("kind/documentation","docs"),
  ("question","question"),("type: question","question"),
  ("kind/question","question")]
STOPWORDS=set("the a an and or to of in on for with is are be this that it as at by from i we you he she they them us our your my me if then than so such into over under after before between about there here which who whom whose will would can could should may might must do does did done have has had having was were been being am not no yes but also just very more most other some any each only own same too".split())
# Interrogatives how, why, what, when, where are kept: they are
# question evidence, preregistered.
_TOKEN=re.compile(r"[a-z0-9]+")
ALPHA=1.0; MIN_DF=2; PACE_SECONDS=7

def features(title,body):
    """Title tokens twice, body tokens once, title bigrams."""
    title_tokens=[t for t in _TOKEN.findall(title.lower())
                  if len(t)>=3 and t not in STOPWORDS]
    body_tokens=[t for t in _TOKEN.findall((body or "").lower())
                 if len(t)>=3 and t not in STOPWORDS]
    counts=collections.Counter()
    for t in title_tokens: counts[t]+=2
    for t in body_tokens: counts[t]+=1
    for a,b in zip(title_tokens,title_tokens[1:]):
        counts[f"{a} {b}"]+=2
    return counts

class NaiveBayes:
    """Multinomial NB, uniform prior, Laplace alpha, fixed in
    the preregistration. Trained only on disjoint profile rows."""
    def __init__(self,alpha=ALPHA,min_df=MIN_DF):
        self.alpha=alpha; self.min_df=min_df
    def fit(self,rows):
        df=collections.Counter(); per_row=[]
        for r in rows:
            counts=features(r["title"],r.get("body_excerpt",""))
            per_row.append((r["category"],counts))
            for tok in counts: df[tok]+=1
        self.vocab={t for t,c in df.items() if c>=self.min_df}
        self.class_counts=collections.Counter(r["category"] for r in rows)
        self.token_counts={c:collections.Counter() for c in CATEGORIES}
        self.token_totals={c:0 for c in CATEGORIES}
        for cat,counts in per_row:
            for tok,n in counts.items():
                if tok in self.vocab:
                    self.token_counts[cat][tok]+=n
                    self.token_totals[cat]+=n
        self.n_train=len(rows)
        return self
    def predict(self,title,body):
        counts=features(title,body)
        vocab_size=max(1,len(self.vocab)); best=None; best_score=None
        scores={}
        for cat in CATEGORIES:
            if not self.class_counts.get(cat):
                scores[cat]=None; continue
            denom=self.token_totals[cat]+self.alpha*vocab_size
            score=math.log(0.25)  # uniform prior, preregistered
            for tok,n in counts.items():
                if tok in self.vocab:
                    score+=n*math.log((self.token_counts[cat][tok]+self.alpha)/denom)
            scores[cat]=round(score,4)
            if best_score is None or score>best_score:
                best,best_score=cat,score
        return best or "bug",scores

def assert_fresh():
    """No fresh slug was a scored or profile repository before.

    Structural check: repo fields, repo lists and profile keys in
    prior proof and dataset artifacts, plus slug mentions in prior
    preregistration docs. A slug mentioned inside an issue body is
    not a scored repository and does not count.
    """
    hits=[]
    def walk(node,path):
        if isinstance(node,dict):
            for key,value in node.items():
                if key in ("repo",) and value in REPOS:
                    hits.append((path,value))
                elif key in ("repos","fresh_repos") and isinstance(value,list):
                    for slug in value:
                        if slug in REPOS: hits.append((path,slug))
                elif key=="profiles" and isinstance(value,dict):
                    for slug in value:
                        if slug in REPOS: hits.append((path,slug))
                else: walk(value,path)
        elif isinstance(node,list):
            for value in node: walk(value,path)
    for path in sorted((ROOT/"runs/benchmark").glob("*")):
        if not path.is_file() or "v9" in path.name.lower(): continue
        rel=str(path.relative_to(ROOT))
        try:
            if path.suffix==".json":
                walk(json.loads(path.read_text(errors="ignore")),rel)
            elif path.suffix==".jsonl":
                for line in path.read_text(errors="ignore").splitlines():
                    if line.strip(): walk(json.loads(line),rel)
        except Exception:
            continue
    for path in sorted((ROOT/"docs").glob("BENCHMARK_V*_PREREGISTRATION.md")):
        if "V9" in path.name: continue
        text=path.read_text(errors="ignore")
        for slug in REPOS:
            if slug in text: hits.append((str(path.relative_to(ROOT)),slug))
    assert not hits,f"fresh repos scored or profiled before: {hits}"
    return hits

_last_call=[0.0]
def gh_get(path):
    for attempt in range(4):
        wait=PACE_SECONDS-(time.time()-_last_call[0])
        if wait>0: time.sleep(wait)
        _last_call[0]=time.time()
        try: status,payload=github_api._request("GET",path)
        except Exception:
            if attempt==3: raise
            time.sleep(10*(attempt+1)); continue
        if status not in (403,429) or attempt==3: return status,payload
        print("rate limited, waiting",flush=True); time.sleep(65)

def fetch_profile(slug):
    rows=[]; seen=set(); scanned=0
    for sort in ("updated","created"):
        for page in range(1,3):
            q=urllib.parse.quote(f"repo:{slug} is:issue is:closed")
            status,payload=gh_get(
              f"/search/issues?q={q}&per_page=100&page={page}&sort={sort}&order=desc")
            if status!=200 or not isinstance(payload,dict):
                print("profile fetch",slug,sort,page,"status",status,flush=True); break
            items=payload.get("items",[])
            if not items: break
            for raw in items:
                scanned+=1
                if "pull_request" in raw or raw["number"] in seen: continue
                labels=[l["name"].lower() for l in raw.get("labels",[])]
                cat=v7.mapped(labels)
                if not cat: continue
                seen.add(raw["number"])
                rows.append({"number":raw["number"],"title":raw["title"],
                  "body_excerpt":(raw.get("body") or "")[:1200],"category":cat,
                  "maintainer_labels":labels})
    profile=build_semantics_profile(slug,rows)
    profile["scanned_closed_issues"]=scanned
    profile["sampled"]=rows
    return profile

def fetch_holdout(slug,per_class,exclude):
    rows=[]; seen=set(exclude); taken={}
    for label,truth in LABEL_QUERIES:
        if taken.get(truth,0)>=per_class: continue
        q=urllib.parse.quote(f'repo:{slug} is:issue is:closed label:"{label}"')
        status,payload=gh_get(f"/search/issues?q={q}&per_page=50&sort=updated&order=desc")
        if status!=200 or not isinstance(payload,dict):
            print("holdout fetch",slug,label,"status",status,flush=True); continue
        for raw in payload.get("items",[]):
            if taken.get(truth,0)>=per_class: break
            if "pull_request" in raw or raw["number"] in seen: continue
            labels=[l["name"].lower() for l in raw.get("labels",[])]
            if v7.mapped(labels)!=truth: continue
            seen.add(raw["number"]); taken[truth]=taken.get(truth,0)+1
            rows.append({"repo":slug,"truth":truth,"maintainer_labels":labels,
              "item":{"number":raw["number"],"kind":"issue","title":raw["title"],
                "body_excerpt":(raw.get("body") or "")[:1200],"labels":[],
                "author":"","created_at":raw.get("created_at",""),
                "comments":raw.get("comments",0)},
              "url":raw.get("html_url","")})
    return rows

def guarded(item,base,profile):
    secondary=secondary_question_proposal(item,base,docs_guard=True)
    primary,new_secondary,record=promote_v7(item,base,secondary,profile,docs_guard=True)
    return primary,secondary,record

def score(rows,key):
    return metrics([dict(r,predicted=r[key],seconds=r.get("seconds",0)) for r in rows])

def confusion(rows,key):
    out={}
    for truth in CATEGORIES:
        out[truth]={p:sum(r["truth"]==truth and r[key]==p for r in rows)
                    for p in CATEGORIES+["error"]}
    return out

def main():
    p=argparse.ArgumentParser(); p.add_argument("--per-class",type=int,default=4)
    a=p.parse_args()
    assert_fresh()
    cache=ROOT/"runs/benchmark/taxonomy-profiles-v9.json"
    profiles=json.loads(cache.read_text()) if cache.exists() else {}
    for slug in REPOS:
        if slug not in profiles:
            profiles[slug]=fetch_profile(slug)
            cache.write_text(json.dumps(profiles,indent=2))
        pr=profiles[slug]
        print("profile",slug,"n",pr["n"],pr["counts"],
              "scanned",pr.get("scanned_closed_issues"),flush=True)
    train_rows=[dict(r,repo=slug) for slug in REPOS
                for r in profiles[slug].get("sampled",[])]
    started=time.time(); clf=NaiveBayes().fit(train_rows)
    train_seconds=round(time.time()-started,3)
    print("training rows",clf.n_train,dict(clf.class_counts),
          "vocab",len(clf.vocab),"train_seconds",train_seconds,flush=True)
    dataset_path=ROOT/"runs/benchmark/dataset-holdout-v9.json"
    if dataset_path.exists(): entries=json.loads(dataset_path.read_text())
    else:
        entries=[]
        for slug in REPOS:
            got=fetch_holdout(slug,a.per_class,set(profiles[slug]["sampled_numbers"]))
            print("holdout",slug,len(got),flush=True); entries+=got
        dataset_path.write_text(json.dumps(entries,indent=2))
    # Disjointness asserted, never assumed.
    for e in entries:
        assert e["item"]["number"] not in set(profiles[e["repo"]]["sampled_numbers"]), \
            f"holdout overlaps profile: {e['repo']} {e['item']['number']}"
    print("holdout total",len(entries),flush=True)
    rows=[]; promotions=[]
    for e in entries:
        item=e["item"]; profile=profiles.get(e["repo"])
        current_base=signal_category(item,"v5")
        current,current_secondary,current_record=guarded(item,current_base,profile)
        started=time.perf_counter()
        try:
            nb_base,nb_scores=clf.predict(item["title"],item["body_excerpt"])
            route="deterministic-learned-profile-nb"
        except Exception as exc:  # counted wrong, never dropped
            nb_base,nb_scores,route="error",{},"error:"+type(exc).__name__
        seconds=round(time.perf_counter()-started,6)
        if nb_base=="error":
            v9,v9_secondary,v9_record="error",None,None
        else:
            v9,v9_secondary,v9_record=guarded(item,nb_base,profile)
        row={"repo":e["repo"],"number":item["number"],"url":e["url"],
          "title":item["title"],"body_excerpt":item["body_excerpt"],
          "truth":e["truth"],"maintainer_labels":e["maintainer_labels"],
          "route":route,"surface_cell":surface_cell(item),"seconds":seconds,
          "current_base_predicted":current_base,"current_predicted":current,
          "current_secondary_question":current_secondary,
          "current_promotion":current_record,
          "v9_base_predicted":nb_base,"v9_predicted":v9,
          "v9_secondary_question":v9_secondary,"v9_promotion":v9_record,
          "v9_log_scores":nb_scores}
        for name,record,base,pred in (
            ("current",current_record,current_base,current),
            ("v9",v9_record,nb_base,v9)):
            if record: promotions.append({"classifier":name,"repo":e["repo"],
              "number":item["number"],"truth":e["truth"],"from":record["from"],
              "to":"question","cell":record["cell"],
              "helped":pred==e["truth"] and base!=e["truth"],
              "hurt":pred!=e["truth"] and base==e["truth"]})
        rows.append(row)
    current_m=score(rows,"current_predicted")
    v9_base_m=score(rows,"v9_base_predicted"); v9_m=score(rows,"v9_predicted")
    keyword=metrics([{"truth":e["truth"],
      "predicted":heuristic_category(e["item"]),"seconds":0} for e in entries])
    q=[r for r in rows if r["truth"]=="question"]
    def secondary_recall(key,sec):
        return round(sum(r[key]=="question" or r[sec]=="question" for r in q)/len(q),4) if q else None
    bug_support=v9_m["per_category"]["bug"]["support"]
    decision={
      "accuracy_at_least_5pp_above_current":
        v9_m["accuracy"]>=current_m["accuracy"]+0.05,
      "feature_recall_at_or_above_current":
        (v9_m["per_category"]["feature"]["recall"] or 0)
        >=(current_m["per_category"]["feature"]["recall"] or 0),
      "docs_recall_at_least_40":
        (v9_m["per_category"]["docs"]["recall"] or 0)>=0.40,
      "question_recall_above_20_and_at_or_above_current":
        (v9_m["per_category"]["question"]["recall"] or 0)>0.20
        and (v9_m["per_category"]["question"]["recall"] or 0)
        >=(current_m["per_category"]["question"]["recall"] or 0),
      "bug_recall_at_least_50_or_not_testable":
        bug_support<4 or (v9_m["per_category"]["bug"]["recall"] or 0)>=0.50,
      "bug_recall_testable":bug_support>=4}
    decision["v9_success"]=all(v for k,v in decision.items()
                               if k!="bug_recall_testable")
    yield_by_repo={slug:sum(r["repo"]==slug for r in rows) for slug in REPOS}
    proof={"benchmark":"v9-learned-profile-classifier",
      "preregistration":"docs/BENCHMARK_V9_PREREGISTRATION.md",
      "route":"deterministic learned profile naive Bayes, no model call",
      "fresh_repos":REPOS,"prior_artifact_slug_hits":[],
      "training":{"rows":clf.n_train,"class_counts":dict(clf.class_counts),
        "vocab_size":len(clf.vocab),"alpha":ALPHA,"min_df":MIN_DF,
        "prior":"uniform","train_seconds":train_seconds,
        "source":"chronological profile scan rows, disjoint from holdout"},
      "profiles":profiles,
      "holdout":{"repos":REPOS,"n":len(rows),"yield_by_repo":yield_by_repo,
        "current_guarded":current_m,"v9_base":v9_base_m,"v9":v9_m,
        "keyword_baseline":keyword,
        "confusion_current":confusion(rows,"current_predicted"),
        "confusion_v9":confusion(rows,"v9_predicted"),
        "current_secondary_question_recall":
          secondary_recall("current_predicted","current_secondary_question"),
        "v9_secondary_question_recall":
          secondary_recall("v9_predicted","v9_secondary_question"),
        "promotions":promotions,
        "errors":sum(r["v9_predicted"]=="error" for r in rows),
        "rows":rows},
      "decision":decision}
    out=ROOT/"runs/benchmark/proof-v9.json"
    out.write_text(json.dumps(proof,indent=2))
    print("n",len(rows),"current",current_m["accuracy"],
          "v9_base",v9_base_m["accuracy"],"v9",v9_m["accuracy"],
          "keyword",keyword["accuracy"],"decision",decision,flush=True)
    print("current per category",current_m["per_category"],flush=True)
    print("v9 per category",v9_m["per_category"],flush=True)
    print("v9 latency",v9_m["latency_seconds"],
          "secondary",proof["holdout"]["v9_secondary_question_recall"],
          "promotions",len(promotions),flush=True)
    return 0
if __name__=="__main__": raise SystemExit(main())
