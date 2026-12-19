"""RepoSitter triage core: deterministic, offline, no credentials.

This is the installable core of RepoSitter. It classifies a GitHub
issue or pull request title and body into one of bug, feature,
question or docs using the presence capped signal classifier with
the question intent guard (the classifier measured in the v13 fresh
holdout: 89 of 160 correct, guard confirmed; see docs/BENCHMARK.md
in the repository). It makes no network calls, needs no API key and
writes nothing anywhere.

The full agent (OpenMinion scan, Portal Gemma classify, quorum,
memory records, approval gated writes) lives in the repository and
needs the optional agent extra: pip install "repositter[agent]".
"""

from __future__ import annotations

from .v10_classifier import classify_v10

CATEGORIES = ("bug", "feature", "question", "docs")

_CATEGORY_LABEL = {
    "bug": "bug",
    "feature": "enhancement",
    "question": "question",
    "docs": "documentation",
}


def classify_issue(title, body="", profile=None):
    """Classify one issue or pull request.

    Args:
        title: Issue or pull request title text.
        body: Optional body text (an excerpt is fine).
        profile: Optional repository semantics profile learned from
            disjoint maintainer labelled history, as built by
            repositter.taxonomy.build_semantics_profile. Without a
            profile the classifier uses text signals only.

    Returns:
        A dict with category, suggested_label, signal_scores,
        secondary_question, surface_cell, promotion and
        zero_signal. ``promotion`` is None unless the item was
        promoted to question on repo history evidence, in which
        case it names the route and the counts behind it.
    """
    item = {"title": str(title or ""), "body_excerpt": str(body or "")}
    record = classify_v10(item, profile=profile)
    category = record["predicted"]
    return {
        "category": category,
        "suggested_label": _CATEGORY_LABEL.get(category, "needs info"),
        "base_category": record["base_predicted"],
        "secondary_question": record["secondary_question"],
        "signal_scores": record["signal_scores"],
        "surface_cell": record["surface_cell"],
        "promotion": record["promotion"],
        "zero_signal": record["zero_signal"],
    }


def classify_items(items, profile=None):
    """Classify many items. Each item is a mapping with title and
    optional body (or body_excerpt) keys. Returns a list of result
    dicts in input order, each carrying the item title."""
    results = []
    for item in items:
        body = item.get("body", item.get("body_excerpt", ""))
        result = classify_issue(item.get("title", ""), body, profile=profile)
        result["title"] = item.get("title", "")
        results.append(result)
    return results


__all__ = ["CATEGORIES", "classify_issue", "classify_items"]
