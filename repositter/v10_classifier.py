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

Question intent guard, added 2026-12-19 after row level diagnosis
of the v7 result (question recall 43.3 percent primary, 73.3
percent secondary) across every labelled set on disk. Cause, in
order: most maintainer question items carry no interrogative
surface at all, they are symptom statements the repository chose
to route as questions, so text intent alone cannot recover them;
the secondary proposal is broad (32 percent precision pooled) and
the promotion gate is what protects accuracy; route A fired on
body only explicit uncertainty, which is mostly issue template
boilerplate, at 12 of 32 precision; and repos whose disjoint
history labels at least 10 percent question had no promotion
route when the matching cell happened to hold no question row.
The guard therefore: recognises QST title markers, requires
route A to have interrogative title or repo question evidence
(cell history or prior at least 5 percent), and adds route C,
repo question prior at least 10 percent plus the secondary
proposal with its vetoes. Legacy v10 routes stay reproducible
with intent_guard=False. Offline pooled result and limits are in
runs/review-closure-2026-12-19/question-guard-eval.json; no fresh
holdout was run for this guard, the sets are the existing
labelled ones, so the pooled gain is in sample evidence, not a
fresh claim.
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
# Intent guard title markers: explicit question routing prefixes
# some repositories use instead of interrogative phrasing.
_QUESTION_TITLE_MARKERS = [r"\[\s*qst\s*\]", r"^\s*qst\s*[:\-]",
                           r"\[\s*question\s*\]"]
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


def signal_scores_v10(item, intent_guard=True):
    """Presence capped scores: title pattern 3, body pattern 1."""
    title = item.get("title", "").lower()
    body = item.get("body_excerpt", "").lower()
    scores = {c: sum(3 * bool(p.search(title)) + bool(p.search(body))
                     for p in pats)
              for c, pats in _COMPILED.items()}
    if intent_guard:
        scores["question"] += sum(
            3 * bool(re.search(p, title)) for p in _QUESTION_TITLE_MARKERS)
    return scores


def signal_category_v10(item, intent_guard=True):
    scores = signal_scores_v10(item, intent_guard=intent_guard)
    best = max(scores, key=scores.get)
    return (best if scores[best] else "bug"), scores


def explicit_uncertainty(item):
    text = item.get("title", "") + " " + item.get("body_excerpt", "")
    return bool(_EXPLICIT_UNCERTAINTY.search(text)
                or _INTERROGATIVE_TITLE.search(item.get("title", "")))


def classify_v10(item, profile=None, intent_guard=True):
    """Return a record with base, secondary, final and promotion.

    Promotion to question requires the v7 secondary proposal
    (uncertainty evidence, no explicit change, no specification
    assertion, docs guard) plus independent evidence: route A
    explicit uncertainty on a bug base, or route B at least one
    question labelled row in the matching repo semantics cell
    learned from disjoint maintainer history.

    With intent_guard (default) route A additionally needs an
    interrogative title or repo question evidence, because body
    only explicit uncertainty is mostly template boilerplate, and
    route C promotes on a repo question prior of at least 10
    percent in disjoint history. intent_guard=False reproduces
    the preregistered v10 routes exactly.
    """
    base, scores = signal_category_v10(item, intent_guard=intent_guard)
    secondary = secondary_question_proposal(item, base, docs_guard=True)
    cell_name = surface_cell(item)
    cell = ((profile or {}).get("cells") or {}).get(cell_name) or {}
    cell_question = (cell.get("counts") or {}).get("question", 0)
    prior_question = ((profile or {}).get("prior") or {}).get("question", 0)
    route = None
    if secondary == "question":
        if base == "bug" and explicit_uncertainty(item) and (
                not intent_guard
                or _INTERROGATIVE_TITLE.search(item.get("title", ""))
                or cell_question >= 1 or prior_question >= 0.05):
            route = "explicit_uncertainty_bug_surface"
        elif cell_question >= 1:
            route = "repo_cell_question_history"
        elif intent_guard and prior_question >= 0.10:
            route = "repo_question_prior"
    promotion = None
    final = base
    if route:
        final = "question"
        promotion = {"from": base, "to": "question", "route": route,
                     "cell": cell_name, "cell_n": cell.get("n", 0),
                     "cell_counts": cell.get("counts", {}),
                     "cell_question_count": cell_question,
                     "question_rate": (cell.get("rates") or {}).get("question", 0),
                     "repo_question_prior": prior_question,
                     "repo": (profile or {}).get("repo")}
    return {"base_predicted": base, "predicted": final,
            "secondary_question": secondary,
            "signal_scores": scores,
            "zero_signal": max(scores.values()) == 0,
            "intent_guard": bool(intent_guard),
            "surface_cell": cell_name, "promotion": promotion}
