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
