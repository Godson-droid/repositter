"""Repo taxonomy profile: learn label conventions from maintainer history.

Some repositories label Docs titled surface improvements as enhancement
or improvement, others as documentation. The profile is learned from
closed issues disjoint from any scored item, and promotion of the
recorded secondary category fires only on profile evidence meeting
preregistered thresholds (docs/BENCHMARK_V4_PREREGISTRATION.md).
No repository name is hard coded and no benchmark label is learned from.
"""
from __future__ import annotations
import math, re

DOCS_TITLE=re.compile(r"^\s*docs?\b|^\s*documentation\b",re.I)
MIN_N=20; MIN_RATE=0.60; MIN_WILSON_LOWER=0.50

def wilson_lower(k,n,z=1.96):
    if not n or n<0: return 0.0
    k=max(0,min(k,n))  # counts outside [0,n] are caller error, not a crash
    p=k/n; d=1+z*z/n
    centre=(p+z*z/(2*n))/d
    margin=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return round(max(0.0,centre-margin),4)

def build_profile(repo,sampled):
    """sampled: list of {number,title,category} disjoint history rows."""
    counts={}
    for r in sampled: counts[r["category"]]=counts.get(r["category"],0)+1
    n=len(sampled)
    return {"repo":repo,"n":n,"counts":counts,
      "feature_rate":round(counts.get("feature",0)/n,4) if n else 0,
      "docs_rate":round(counts.get("docs",0)/n,4) if n else 0,
      "feature_wilson_lower":wilson_lower(counts.get("feature",0),n),
      "docs_wilson_lower":wilson_lower(counts.get("docs",0),n),
      "sampled_numbers":[r["number"] for r in sampled]}

def _evidence(profile,category):
    return (profile and profile["n"]>=MIN_N
      and profile[f"{category}_rate"]>=MIN_RATE
      and profile[f"{category}_wilson_lower"]>MIN_WILSON_LOWER)

def promote(item,primary,secondary,profile):
    """Return (primary,secondary,promotion_record_or_None).

    Secondary becomes primary only when the repo profile, learned from
    disjoint maintainer history, shows that taxonomy for Docs titled
    issues at the preregistered thresholds.
    """
    if not secondary or not DOCS_TITLE.search(item["title"]):
        return primary,secondary,None
    pair={("docs","feature"):"feature",("feature","docs"):"docs"}
    target=pair.get((primary,secondary))
    if not target or not _evidence(profile,target):
        return primary,secondary,None
    record={"from":primary,"to":target,"repo":profile["repo"],
      "profile_n":profile["n"],"profile_counts":profile["counts"],
      f"{target}_rate":profile[f"{target}_rate"],
      f"{target}_wilson_lower":profile[f"{target}_wilson_lower"]}
    return target,primary,record

# V5 surface profiles, preregistered in
# docs/BENCHMARK_V5_PREREGISTRATION.md. Larger disjoint profiles:
# docs surface and question surface, recent 50 labelled rows each.
DOCS_SURFACE=re.compile(r"documentation|docs?\b|example|guide|tutorial|readme|clarif|document",re.I)
QUESTION_SURFACE=re.compile(r"^\s*(how|why|what|when|where|is|are|can|could|does|do|should)\b|\?\s*$|how (do|to|can)|is it possible|can i|why (does|is|do)|supported|expected behaviou?r|am i missing|is this (intended|expected|normal)",re.I)

def build_surface_profile(repo,surface,sampled):
    counts={}
    for r in sampled: counts[r["category"]]=counts.get(r["category"],0)+1
    n=len(sampled)
    return {"repo":repo,"surface":surface,"n":n,"counts":counts,
      "rates":{c:round(counts.get(c,0)/n,4) if n else 0 for c in ("bug","feature","docs","question")},
      "wilson_lower":{c:wilson_lower(counts.get(c,0),n) for c in ("bug","feature","docs","question")},
      "sampled_numbers":[r["number"] for r in sampled]}

def _surface_evidence(profile,category):
    return bool(profile and profile["n"]>=MIN_N
      and profile["rates"].get(category,0)>=MIN_RATE
      and profile["wilson_lower"].get(category,0)>MIN_WILSON_LOWER)

def promote_v5(item,primary,secondary,profiles,question_intent=False):
    """Profile promotion for docs and question surfaces.

    profiles: {docs_surface: profile, question_surface: profile}.
    Same thresholds as v4. Recorded with evidence, never silent.
    """
    profiles=profiles or {}
    docs_profile=profiles.get("docs_surface")
    question_profile=profiles.get("question_surface")
    target=None; profile=None; surface=None
    if primary=="feature" and secondary=="docs" and _surface_evidence(docs_profile,"docs"):
        target,profile,surface="docs",docs_profile,"docs_surface"
    elif primary=="docs" and secondary=="feature" and _surface_evidence(docs_profile,"feature"):
        target,profile,surface="feature",docs_profile,"docs_surface"
    elif primary in ("bug","feature") and secondary=="question" and question_intent and _surface_evidence(question_profile,"question"):
        target,profile,surface="question",question_profile,"question_surface"
    elif primary=="question":
        for cand in ("bug","feature"):
            if _surface_evidence(question_profile,cand):
                target,profile,surface=cand,question_profile,"question_surface"; break
    if not target:
        return primary,secondary,None
    record={"from":primary,"to":target,"repo":profile["repo"],"surface":surface,
      "profile_n":profile["n"],"profile_counts":profile["counts"],
      f"{target}_rate":profile["rates"][target],
      f"{target}_wilson_lower":profile["wilson_lower"][target]}
    return target,primary,record

# V6 symptom stated maintainer question profile, preregistered in
# docs/BENCHMARK_V6_PREREGISTRATION.md. Larger disjoint history:
# symptom surface and symptom uncertainty surface, recent 100 each,
# scanned from up to 2000 recent closed issues per repository.
def promote_v6(item,primary,secondary,profiles,symptom=False):
    """Profile promotion on the symptom uncertainty surface.

    Same thresholds as v4 and v5. Recorded with evidence, never
    silent. Zero promotions when no profile meets thresholds is a
    publishable result, not a reason to lower the bar.
    """
    profiles=profiles or {}
    profile=profiles.get("symptom_uncertainty_surface")
    target=None
    if symptom and primary in ("bug","feature","docs") and _surface_evidence(profile,"question"):
        target="question"
    elif primary=="question":
        for cand in ("bug","feature","docs"):
            if _surface_evidence(profile,cand):
                target=cand; break
    if not target:
        return primary,secondary,None
    record={"from":primary,"to":target,"repo":profile["repo"],
      "surface":"symptom_uncertainty_surface",
      "profile_n":profile["n"],"profile_counts":profile["counts"],
      f"{target}_rate":profile["rates"][target],
      f"{target}_wilson_lower":profile["wilson_lower"][target]}
    return target,primary,record

# V7 repo label semantics, preregistered in
# docs/BENCHMARK_V7_PREREGISTRATION.md. Question is a repository
# workflow label, not only a phrasing class: conditional cells over
# all labelled history replace the bug dominated symptom surface.
import copy as _copy
_SPEC_ASSERT=re.compile(r"traceback|exception|crash|regression|segfault|panic:|according to (the )?docs|documentation says|expected .{0,80}actual|violates|should return|must return",re.I)
_LIMITATION=re.compile(r"does not support|not supported|no support|missing|limitation|unable to|cannot|can't",re.I)
_CHANGE=re.compile(r"feature request|please add|add support|implement|enhancement|request(?:ing)? (a|an|the)? ?(feature|option|support)",re.I)
_INTERROGATIVE=re.compile(r"^\s*(how|why|what|when|where|is|are|can|could|does|do|should)\b|\?\s*$",re.I)
_SYMPTOM=re.compile(r"fail|error|does not|doesn't|not working|incompatible|wrong|unexpected|crash|cannot|can't|unable|missing|ignored|no effect|throws|broken|regression|not applied|not support|not honored|not honoured|typeerror|valueerror|exception",re.I)
_UNCERTAIN=re.compile(r"expected|intended|should|why|how|is this|not sure|maybe|seems|appears|help|workaround|am i|\?|install|compatib|supported|any (way|idea)|not honored|not honoured",re.I)

def surface_cell(item):
    title=item.get("title",""); text=title+" "+item.get("body_excerpt","")
    if _CHANGE.search(text): return "explicit_change"
    if DOCS_TITLE.search(title) or DOCS_SURFACE.search(title): return "docs_surface"
    if _INTERROGATIVE.search(title): return "interrogative"
    if _SYMPTOM.search(title) and _SPEC_ASSERT.search(text): return "symptom_spec"
    if _SYMPTOM.search(title) and _UNCERTAIN.search(text): return "symptom_uncertainty"
    if _LIMITATION.search(text): return "limitation"
    if _SYMPTOM.search(title): return "symptom_uncertainty"
    return "other"

def build_semantics_profile(repo,sampled):
    """sampled rows: {number,title,body_excerpt,category,maintainer_labels}."""
    cells={}; counts={}
    for r in sampled:
        cell=surface_cell(r); counts[r["category"]]=counts.get(r["category"],0)+1
        c=cells.setdefault(cell,{"n":0,"counts":{},"sampled_numbers":[]})
        c["n"]+=1; c["counts"][r["category"]]=c["counts"].get(r["category"],0)+1
        c["sampled_numbers"].append(r["number"])
    n=len(sampled)
    for c in cells.values():
        c["rates"]={k:round(c["counts"].get(k,0)/c["n"],4) if c["n"] else 0 for k in ("bug","feature","docs","question")}
        c["wilson_lower"]={k:wilson_lower(c["counts"].get(k,0),c["n"]) for k in ("bug","feature","docs","question")}
    return {"repo":repo,"n":n,"counts":counts,
      "prior":{k:round(counts.get(k,0)/n,4) if n else 0 for k in ("bug","feature","docs","question")},
      "cells":cells,"sampled_numbers":[r["number"] for r in sampled],
      "corrections_applied":0}

def secondary_question_proposal(item,primary,docs_guard=True):
    """Held proposal second label; never counted as primary recall."""
    if primary not in ("bug","feature","docs"): return None
    text=item.get("title","")+" "+item.get("body_excerpt","")
    if _CHANGE.search(text) or _SPEC_ASSERT.search(text): return None
    if docs_guard and primary=="docs" and surface_cell(item)=="docs_surface":
        return None
    if _INTERROGATIVE.search(item.get("title","")) or _UNCERTAIN.search(text):
        return "question"
    return None

def promote_v7(item,primary,secondary,profile,docs_guard=True):
    if secondary!="question" or not profile: return primary,secondary,None
    text=item.get("title","")+" "+item.get("body_excerpt","")
    if _CHANGE.search(text) or _SPEC_ASSERT.search(text):
        return primary,secondary,None
    cell_name=surface_cell(item)
    if docs_guard and primary=="docs" and cell_name=="docs_surface":
        return primary,secondary,None
    cell=(profile.get("cells") or {}).get(cell_name)
    if not cell: return primary,secondary,None
    qrate=cell["rates"].get("question",0); plurality=max(cell["rates"].values()) if cell["rates"] else 0
    prior_q=(profile.get("prior") or {}).get("question",0)
    # Docs plurality guard applies to both branches. The prior
    # branch previously bypassed plurality, so a docs majority cell
    # (docs 0.667, question 0.333 in the v7 ruff profile) promoted
    # docs items to question on repo prior alone: five of the ten
    # v7 promotions hurt, all of them that shape, and docs recall
    # fell to 33.3 percent unguarded. A high repo question prior
    # may lower the cell rate bar, never override a cell that is
    # mostly docs, where the remedy is concrete. Bug majority
    # symptom cells stay promotable: question is the routing
    # alternative there and maintainer correction learning must be
    # able to flip them.
    plurality_category=max(cell["rates"],key=cell["rates"].get) if cell["rates"] else None
    docs_plurality_block=(plurality_category=="docs"
      and qrate<plurality-0.10)
    fire=(cell["n"]>=12 and not docs_plurality_block
      and ((qrate>=0.35 and qrate>=plurality-0.10)
           or (prior_q>=0.15 and qrate>=0.30)))
    if not fire: return primary,secondary,None
    record={"from":primary,"to":"question","repo":profile["repo"],"cell":cell_name,
      "cell_n":cell["n"],"cell_counts":cell["counts"],"question_rate":qrate,
      "question_wilson_lower":cell["wilson_lower"].get("question",0),
      "repo_question_prior":prior_q,"corrections_applied":profile.get("corrections_applied",0)}
    return "question",primary,record

def apply_correction(profile,correction):
    """Approved maintainer correction updates repo semantics profile.

    Returns a new profile; original history is not rewritten and no
    GitHub write occurs. Correction: {repo,cell,to_category}.
    """
    if not profile or not isinstance(correction,dict) \
      or correction.get("repo") not in (None,profile.get("repo")) \
      or correction.get("to_category") not in ("bug","feature","docs","question"):
        # An unknown category would inflate n while leaving the
        # four category rates summing below one.
        return profile
    out=_copy.deepcopy(profile); cat=correction["to_category"]
    cell_name=correction.get("cell") or "other"
    cell=out.setdefault("cells",{}).setdefault(cell_name,{"n":0,"counts":{},"sampled_numbers":[]})
    cell["n"]+=1; cell["counts"][cat]=cell["counts"].get(cat,0)+1
    cell["rates"]={k:round(cell["counts"].get(k,0)/cell["n"],4) for k in ("bug","feature","docs","question")}
    cell["wilson_lower"]={k:wilson_lower(cell["counts"].get(k,0),cell["n"]) for k in ("bug","feature","docs","question")}
    out["n"]=out.get("n",0)+1; out["counts"][cat]=out["counts"].get(cat,0)+1
    out["prior"]={k:round(out["counts"].get(k,0)/out["n"],4) for k in ("bug","feature","docs","question")}
    out["corrections_applied"]=out.get("corrections_applied",0)+1
    return out
