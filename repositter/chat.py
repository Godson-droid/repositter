"""Conversational maintainer chat over RepoSitter state.

Camit style surface: a maintainer talks to the triage agent instead of
only reading reports. The chat is grounded, not free form: it answers
from the last verdict in the conversation, the benchmark and findings
facts, and the approval gate rules, and it can classify a pasted issue
through the multi router quorum. Every reply names its grounding so a
judge can check it. Writes are never executed from chat; the chat can
only explain the held proposal and what approval would do.
"""
from __future__ import annotations

import re

FACTS = {
    "benchmark": (
        "Benchmark: 90 labelled closed issues frozen before the run, "
        "calibrated ensemble 68.9 percent accuracy (62 of 90) against a "
        "52.2 percent keyword baseline. Frozen 36 subset 66.7 percent "
        "against 63.9 percent plain control on the same model. Docs "
        "recall on the frozen set rose 41.7 to 66.7 percent; feature "
        "recall 40.0 percent expanded is the published weak spot. "
        "Proof: runs/benchmark/proof-expanded90.json, docs/BENCHMARK.md."),
    "findings": (
        "22 numbered findings in FINDINGS.md. Headlines: F21 Portal "
        "Gemma reasoning starves low token budgets, usable JSON needs "
        "max_tokens 512 or more; F22 Portal route failure shapes. Two "
        "upstream issues filed: openminion issue 805 with fix pull "
        "request 815 merged, and issue 1230 on tool names leaking into "
        "submit_output only calls, with redacted evidence replied."),
    "gate": (
        "Every GitHub write is held at the approval gate. Propose held "
        "with zero writes on SDK 0.1.27; approved resume executed "
        "exactly one mock write with zero real GitHub writes. Chat "
        "cannot approve or execute a write; it can only explain what "
        "is held and what approval would do."),
    "routes": (
        "Classify routes: Portal Gemma first when CORTENSOR_API_KEY is "
        "set (max_tokens floored at 512, one retry at 1024 on empty "
        "reasoning), bounded subagent fallback on capacity or invalid "
        "output. Quorum mode votes Portal, Gemini and Groq "
        "independently, keeps dissent, and reports per router latency."),
    "memory": (
        "RepoSitter remembers: scan skips items already recorded in "
        "persistent memory, each verdict is recorded with store read "
        "back, and a silent refusal was caught by read back and "
        "retried until the record landed."),
}

HELP = (
    "Ask me to classify an issue (paste title and body), why a verdict "
    "got its category, what the benchmark or findings say, how the "
    "approval gate works, which classify routes exist, or what "
    "RepoSitter remembers. I answer from recorded proof and I never "
    "execute a GitHub write from chat.")


def _last_verdict(history: list[dict]) -> dict | None:
    for turn in reversed(history or []):
        verdict = turn.get("verdict") if isinstance(turn, dict) else None
        if verdict:
            return verdict
    return None


def _explain_verdict(verdict: dict) -> str:
    report = verdict.get("report") or {}
    votes = verdict.get("votes") or []
    lines = [
        f"Consensus {verdict.get('consensus_category')} "
        f"({verdict.get('agreement')}, confidence "
        f"{verdict.get('confidence')})."]
    for vote in votes:
        if vote.get("ok"):
            lines.append(
                f"{vote['router']} ({vote['model']}) voted "
                f"{vote['category']} in {vote['seconds']}s.")
        else:
            lines.append(
                f"{vote['router']} did not answer: {vote.get('error')}.")
    if verdict.get("dissent"):
        lines.append("Dissent is preserved above, not averaged away.")
    if report.get("summary"):
        lines.append(f"Summary: {report['summary']}")
    if report.get("suggested_next_action"):
        lines.append(f"Next action: {report['suggested_next_action']}")
    lines.append(
        "The label write stays held at the approval gate until a "
        "maintainer approves it.")
    return " ".join(lines)


def chat_reply(message: str, history: list[dict] | None = None,
               classify_fn=None) -> dict:
    """One grounded chat turn. Returns reply, intent and grounding."""
    text = (message or "").strip()
    low = text.lower()
    history = history or []

    def answer(intent, reply, grounding, verdict=None):
        out = {"ok": True, "intent": intent, "reply": reply,
               "grounding": grounding}
        if verdict is not None:
            out["verdict"] = verdict
        return out

    if not text or low in {"help", "hi", "hello", "hey"}:
        return answer("help", HELP, "chat capabilities")
    if re.search(r"\b(benchmark|accuracy|baseline|recall)\b", low):
        return answer("benchmark", FACTS["benchmark"], "docs/BENCHMARK.md")
    if re.search(r"\b(finding|findings|upstream|issue 805|issue 1230|f21|f22)\b", low):
        return answer("findings", FACTS["findings"], "FINDINGS.md")
    if re.search(r"\b(approve|approval|gate|write|label it|apply)\b", low) \
            and not low.startswith("classify"):
        return answer("gate", FACTS["gate"], "approval gate proof")
    if re.search(r"\b(route|routes|portal|gemma|groq|gemini|quorum|router)\b", low) \
            and "classify" not in low:
        return answer("routes", FACTS["routes"], "docs/PORTAL_ROUTE.md")
    if re.search(r"\b(remember|memory|already triaged|skip)\b", low):
        return answer("memory", FACTS["memory"], "record stage proof")
    if re.search(r"\b(why|explain|dissent|disagree|consensus)\b", low):
        verdict = _last_verdict(history)
        if verdict:
            return answer("explain", _explain_verdict(verdict),
                          "last quorum verdict in this conversation")
        return answer(
            "explain",
            "No verdict in this conversation yet. Paste an issue with "
            "classify and I will show every router vote, then explain "
            "the consensus and any dissent.",
            "conversation history")
    if low.startswith("classify") or len(text) > 80:
        payload = re.sub(r"^classify[:\s]*", "", text, flags=re.I)
        title, _, body = payload.partition("\n")
        item = {"number": 0, "kind": "issue", "title": title.strip()[:200],
                "body_excerpt": body.strip()[:3000], "labels": [],
                "author": "", "created_at": "", "comments": 0}
        if classify_fn is None:
            from .quorum import quorum_classify
            classify_fn = lambda it: quorum_classify(it).public()
        verdict = classify_fn(item)
        return answer("classify", _explain_verdict(verdict),
                      "multi router quorum vote", verdict=verdict)
    return answer("help", HELP, "chat capabilities")
