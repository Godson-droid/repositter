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
    if not n: return 0.0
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
