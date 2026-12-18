"""V10 deterministic docs and question classifier, preregistered.

docs/BENCHMARK_V10_PREREGISTRATION.md was written before any v10
profile fetch, holdout fetch or scoring. Two repairs over the v5
signal base plus guarded v7 promotion: presence capped expanded
signals (a pattern counts once in the title at weight 3 and once
in the body at weight 1, so repeated template body words cannot
outvote a title, and docs markers, feature imperatives and bug
markers are recognised wherever they sit in the title), and two
route question promotion (explicit uncertainty on a bug surface,
or any question labelled history in the matching repo semantics
cell), because the v7 promotion thresholds starved on sparse
minority question labels and fired zero times across 103 fresh
v8 rows. The docs guard, explicit change veto and specification
assertion veto from v7 are retained through
secondary_question_proposal. No repository name rule, no
maintainer label feature, labels are stripped before this runs.
"""
from __future__ import annotations
import re
from .taxonomy import secondary_question_proposal, surface_cell

PATTERNS_V10 = {
    "docs": [r"\[\s*docs?\s*\]", r"^\s*docs?\s*[:\-]", r"\bdocs?\b",
             r"\bdocumentation\b", r"\breadme\b", r"\bexamples?\b",
             r"\bguide\b", r"\btutorial\b", r"\bclarif\w*\b",
             r"\bdocument(?:ed|ing|ation)?\b", r"\btypo\b"],
    "feature": [r"\bfeature request\b", r"\bplease add\b",
                r"\badd support\b", r"\bsupport for\b",
                r"\benhancement\b", r"\bwould be nice\b",
                r"\bconsider adding\b", r"\bproposal\b", r"\brfe\b",
                r"\bnew (?:rule|option|feature|api)\b",
                r"^\s*(?:add|support|allow|enable|implement|introduce|expose|make|keep|preserve|upgrade|update|change|provide|offer)\b",
                r"\ballow(?:s|ing)?\b", r"\benable(?:s|d)?\b",
                r"\boption\b", r"\bability to\b",
                r"\bmake it possible\b", r"\bdeprecat\w*\b",
                r"\btracking issue\b"],
    "bug": [r"\[\s*bug\s*\]", r"^\s*bug\s*[:\-]", r"\bcrash\w*\b",
            r"\bregression\b", r"\btraceback\b", r"\bexception\b",
            r"\bnot working\b", r"\bbroken\b",
            r"\bfail(?:s|ed|ing|ure)?\b", r"\berror\b",
            r"\bdoes not\b", r"\bdoesn't\b", r"\bignored\b",
            r"\bwrong\b", r"\bunexpected\b", r"\btypeerror\b",
            r"\bvalueerror\b"],
    "question": [r"^\s*(?:how|why|what|when|where|is|are|can|could|does|do|should)\b",
                 r"\?\s*$", r"\bhow (?:do|to|can)\b",
                 r"\bis it possible\b", r"\bcan i\b",
                 r"\bwhy (?:does|is|do)\b", r"\bam i missing\b",
                 r"\bexpected behaviou?r\b",
                 r"\bis this (?:intended|expected|normal)\b",
                 r"\bany (?:way|idea|help)\b",
                 r"^\s*question\s*[:\-]"],
}
_COMPILED = {c: [re.compile(p) for p in pats]
             for c, pats in PATTERNS_V10.items()}
_EXPLICIT_UNCERTAINTY = re.compile(
    r"is this (?:intended|expected|normal)|am i missing|"
    r"is it possible|any (?:way|idea)|how (?:do|to|can) i|"
    r"why (?:does|is|do)|expected behaviou?r|"
    r"not sure (?:if|whether|how)|should (?:this|it) (?:work|be)|"
    r"is (?:this|it) supported|workaround", re.I)
_INTERROGATIVE_TITLE = re.compile(
    r"^\s*(?:how|why|what|when|where|is|are|can|could|does|do|should)\b"
    r"|\?\s*$", re.I)


def signal_scores_v10(item):
    """Presence capped scores: title pattern 3, body pattern 1."""
    title = item.get("title", "").lower()
    body = item.get("body_excerpt", "").lower()
    return {c: sum(3 * bool(p.search(title)) + bool(p.search(body))
                   for p in pats)
            for c, pats in _COMPILED.items()}


def signal_category_v10(item):
    scores = signal_scores_v10(item)
    best = max(scores, key=scores.get)
    return (best if scores[best] else "bug"), scores


def explicit_uncertainty(item):
    text = item.get("title", "") + " " + item.get("body_excerpt", "")
    return bool(_EXPLICIT_UNCERTAINTY.search(text)
                or _INTERROGATIVE_TITLE.search(item.get("title", "")))


def classify_v10(item, profile=None):
    """Return a record with base, secondary, final and promotion.

    Promotion to question requires the v7 secondary proposal
    (uncertainty evidence, no explicit change, no specification
    assertion, docs guard) plus independent evidence: route A
    explicit uncertainty on a bug base, or route B at least one
    question labelled row in the matching repo semantics cell
    learned from disjoint maintainer history.
    """
    base, scores = signal_category_v10(item)
    secondary = secondary_question_proposal(item, base, docs_guard=True)
    cell_name = surface_cell(item)
    cell = ((profile or {}).get("cells") or {}).get(cell_name) or {}
    cell_question = (cell.get("counts") or {}).get("question", 0)
    route = None
    if secondary == "question":
        if base == "bug" and explicit_uncertainty(item):
            route = "explicit_uncertainty_bug_surface"
        elif cell_question >= 1:
            route = "repo_cell_question_history"
    promotion = None
    final = base
    if route:
        final = "question"
        promotion = {"from": base, "to": "question", "route": route,
                     "cell": cell_name, "cell_n": cell.get("n", 0),
                     "cell_counts": cell.get("counts", {}),
                     "cell_question_count": cell_question,
                     "question_rate": (cell.get("rates") or {}).get("question", 0),
                     "repo": (profile or {}).get("repo")}
    return {"base_predicted": base, "predicted": final,
            "secondary_question": secondary,
            "signal_scores": scores,
            "zero_signal": max(scores.values()) == 0,
            "surface_cell": cell_name, "promotion": promotion}
