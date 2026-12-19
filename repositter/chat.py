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
        "Benchmark: 90 labelled closed issues frozen before the run. "
        "V2 capability remedy ensemble, preregistered before its run, "
        "70.0 percent accuracy (63 of 90) against a 52.2 percent "
        "keyword baseline; v1 was 68.9 percent. Frozen 36 subset v2 "
        "69.4 percent. Feature recall rose 40.0 to 45.0 percent and "
        "remains the published weak spot; docs recall 56.7 percent. "
        "V3 boundary adjudication was preregistered and published as "
        "a negative result at 68.9 percent, feature recall unchanged, "
        "so v2 rubric stays base; secondary category capture records "
        "the docs enhancement boundary. V4 repo taxonomy profile "
        "learned from disjoint maintainer history promotes secondary "
        "only on profile evidence: frozen 81.1 percent, feature "
        "recall 95.0 percent, fresh holdout 48.5 percent base and v4, "
        "question recall 20.0 and docs recall 40.0 percent weak. "
        "V5 preregistered larger fresh holdout 75 issues: 53.3 percent, "
        "docs recall 61.5 percent, question recall 9.5 percent, "
        "latency mean 5.957s p95 15.71s, 17 errors counted wrong, "
        "mixed negative, prior default stands. "
        "V6 symptom stated question preregistered, larger disjoint "
        "profiles bug dominated, fresh holdout 56 blocked by free "
        "later completion pass 33 of 56 completed, 23 errors counted wrong, accuracy 35.7 percent, "
        "infrastructure blocked negative, question not fixed. "
        "V7 repo label semantics: conditional cells over all "
        "labelled history, secondary question proposal reported "
        "separately, maintainer correction learning on approval. "
        "V8 fresh guard confirmation neutral across 103 rows in 16 "
        "fresh repositories, guard never fired and remains unconfirmed. "
        "Proof: runs/benchmark/proof-expanded90-v2.json, "
        "docs/BENCHMARK.md."),
    "findings": (
        "22 numbered findings in FINDINGS.md. Headlines: F21 Portal "
        "Gemma reasoning starves low token budgets, usable JSON needs "
        "max_tokens 512 or more; F22 Portal route failure shapes. "
        "Confirmation matrix: 1 maintainer confirmed with merged fix, "
        "5 filed upstream without maintainer confirmation (issues 1230, "
        "1275, 1280, 1281 and 1304), 14 self "
        "reported, 2 historical. Upstream: issue 805 with fix pull "
        "request 815 merged, issue 1230 on tool names leaking into "
        "submit_output only calls with redacted evidence replied, and "
        "F2 issue 1275 narrowed after maintainer review: repository "
        "qualified skill list exposes the pending skill on 0.1.27, so "
        "the broad list invisibility claim is withdrawn. Remaining "
        "gap is default list and versionless lookup returning no "
        "skills or NOT_FOUND without pointing to that view or "
        "admission. Issue 1280 covers memory key canonicalization; issue "
        "1281 covers telemetry response shape and internal call stats."),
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
    "got its category, to compare verdicts in this conversation, who "
    "dissented, what label is held, to record a correction or a note, "
    "what the benchmark or findings say, how the approval gate works, "
    "which classify routes exist, or what RepoSitter remembers. I "
    "answer from recorded proof and this conversation, and I never "
    "execute a GitHub write from chat.")

CATEGORIES = ("bug", "feature", "docs", "question")


def _turns(history) -> list[dict]:
    # History arrives from the endpoint caller, so it is untrusted
    # shape: anything that is not a list of turn objects is no history.
    if not isinstance(history, list):
        return []
    return [turn for turn in history if isinstance(turn, dict)]


def _verdicts(history: list[dict]) -> list[dict]:
    return [turn["verdict"] for turn in _turns(history)
            if isinstance(turn.get("verdict"), dict) and turn["verdict"]]


def _last_verdict(history: list[dict]) -> dict | None:
    verdicts = _verdicts(history)
    return verdicts[-1] if verdicts else None


def _corrections(history: list[dict]) -> list[dict]:
    return [turn["correction"] for turn in _turns(history)
            if isinstance(turn.get("correction"), dict)
            and turn["correction"]]


def _notes(history: list[dict]) -> list[str]:
    return [turn["note"] for turn in _turns(history)
            if isinstance(turn.get("note"), str) and turn["note"]]


def _dict_rows(value) -> list[dict]:
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, dict)]


def _verdict_line(index: int, verdict: dict) -> str:
    dissent = ", ".join(
        f"{d.get('router')} voted {d.get('category')}"
        for d in _dict_rows(verdict.get("dissent"))) or "no dissent"
    failed = ", ".join(
        str(vote.get("router")) for vote in _dict_rows(verdict.get("votes"))
        if not vote.get("ok"))
    line = (f"Verdict {index}: {verdict.get('consensus_category')} "
            f"({verdict.get('agreement')}, confidence "
            f"{verdict.get('confidence')}, {dissent}")
    if failed:
        line += f", no answer from {failed}"
    return line + ")."


def _explain_verdict(verdict: dict) -> str:
    report = verdict.get("report")
    if not isinstance(report, dict):
        report = {}
    votes = _dict_rows(verdict.get("votes"))
    lines = [
        f"Consensus {verdict.get('consensus_category')} "
        f"({verdict.get('agreement')}, confidence "
        f"{verdict.get('confidence')})."]
    for vote in votes:
        if vote.get("ok"):
            lines.append(
                f"{vote.get('router')} ({vote.get('model')}) voted "
                f"{vote.get('category')} in {vote.get('seconds')}s.")
        else:
            lines.append(
                f"{vote.get('router')} did not answer: {vote.get('error')}.")
    if _dict_rows(verdict.get("dissent")):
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
    text = (message or "").strip() if isinstance(message, str) else ""
    low = text.lower()
    history = _turns(history)
    # An explicit classify request wins over every fact keyword the
    # pasted issue happens to contain ("please classify: cannot
    # write...", "...the benchmark page is wrong...").
    explicit_classify = bool(
        re.match(r"(?:please\s+)?classify\b", low))
    # A long pasted issue is classified, not answered from facts,
    # unless it is plainly a question to the chat. Short messages
    # keep the keyword intents below exactly as before.
    pasted_issue = len(text) > 80 and not re.match(
        r"(?:what|why|how|which|who|when|can you|could you|do you|"
        r"is there|are there|tell me|explain|compare|summar)", low)

    def answer(intent, reply, grounding, verdict=None, **extra):
        out = {"ok": True, "intent": intent, "reply": reply,
               "grounding": grounding}
        if verdict is not None:
            out["verdict"] = verdict
        out.update(extra)
        return out

    if not text or low in {"help", "hi", "hello", "hey"}:
        return answer("help", HELP, "chat capabilities")
    # Conversation memory intents come before fact intents: they refer
    # to this conversation, not to recorded proof.
    verdicts = _verdicts(history)
    if not explicit_classify and re.search(
            r"\b(what did i (ask|tell) you to remember|"
            r"my notes|notes i (gave|left))\b", low):
        notes = _notes(history)
        reply = ("Notes you left in this conversation: "
                 + "; ".join(notes) + ".") if notes else (
            "You have not left any notes in this conversation yet. "
            "Say remember followed by the note and I will keep it here.")
        return answer("notes", reply, "conversation notes")
    note_match = re.match(r"(?:please\s+)?(?:remember|note)(?:\s+that)?"
                          r"[:\s]+(.+)", text, flags=re.I)
    if note_match and not explicit_classify \
            and not re.search(r"\b(benchmark|finding)", low):
        note = note_match.group(1).strip()
        return answer(
            "note",
            f"Noted in this conversation: {note}. It stays in this "
            "conversation history; nothing is written to GitHub.",
            "conversation notes", note=note)
    correction = re.search(
        r"\b(?:actually|override|correct(?:ion)?|mark|change|set)"
        r"\b[^.]*?\b(bug|feature|docs|question)\b", low)
    if correction and verdicts and not explicit_classify \
            and not pasted_issue:
        category = correction.group(1)
        held = verdicts[-1].get("consensus_category")
        if category == held:
            # A no-op correction must not enter the learning record:
            # it would inflate the semantics profile with a verdict
            # the maintainer never actually changed.
            return answer(
                "correction",
                f"Verdict {len(verdicts)} is already {category}; "
                "no correction recorded and nothing is written.",
                "maintainer correction in this conversation")
        verdict = verdicts[-1]
        record = {"from_category": held, "to_category": category,
                  "verdict_index": len(verdicts),
                  "repo": verdict.get("repo"),
                  "cell": verdict.get("surface_cell") or "other",
                  "learning": "repo semantics profile cell updates on approval"}
        return answer(
            "correction",
            f"Correction recorded for verdict {len(verdicts)}: "
            f"maintainer category {category} replaces quorum consensus "
            f"{held} in this conversation. The correction is held with "
            "the proposal at the approval gate; chat does not apply "
            "the label or execute any GitHub write.",
            "maintainer correction in this conversation",
            correction=record)
    if not explicit_classify and not pasted_issue and re.search(
            r"\b(compare|comparison|all verdicts|every verdict)\b", low):
        if not verdicts:
            return answer(
                "compare",
                "No verdicts in this conversation yet. Classify an "
                "issue first, then ask me to compare.",
                "conversation history")
        lines = [_verdict_line(i + 1, v) for i, v in enumerate(verdicts)]
        corrections = _corrections(history)
        if corrections:
            lines.append("Maintainer corrections: " + "; ".join(
                f"verdict {c.get('verdict_index')} "
                f"{c.get('from_category')} to {c.get('to_category')}"
                for c in corrections) + ".")
        return answer("compare", " ".join(lines),
                      "all quorum verdicts in this conversation")
    if not explicit_classify and not pasted_issue and re.search(
            r"\b(how many|summary|summarise|summarize|recap)\b",
            low) and re.search(
                r"\b(classif|verdict|conversation|session|so far)\b", low):
        counts = {c: sum(v.get("consensus_category") == c
                          for v in verdicts) for c in CATEGORIES}
        other = len(verdicts) - sum(counts.values())
        if other:
            counts["other"] = other
        dissent_count = sum(
            1 for v in verdicts if _dict_rows(v.get("dissent")))
        reply = (
            f"This conversation: {len(verdicts)} verdicts "
            f"({', '.join(f'{c} {n}' for c, n in counts.items())}), "
            f"{dissent_count} with dissent preserved, "
            f"{len(_corrections(history))} maintainer corrections, "
            f"{len(_notes(history))} notes. Every label write remains "
            "held at the approval gate.")
        return answer("summary", reply, "conversation history")
    reference = None
    if re.search(r"\bfirst verdict\b", low) and verdicts:
        reference = verdicts[0]
    elif re.search(r"\b(previous|earlier) verdict\b", low) \
            and len(verdicts) > 1:
        reference = verdicts[-2]
    else:
        category_ref = re.search(
            r"\bthe (bug|feature|docs|question) one\b", low)
        router_ref = re.search(
            r"\bwhere (portal|gemini|groq)\b[^.]*\b(dissent|disagree)",
            low)
        if category_ref:
            reference = next(
                (v for v in reversed(verdicts)
                 if v.get("consensus_category") == category_ref.group(1)),
                None)
        elif router_ref:
            reference = next(
                (v for v in reversed(verdicts)
                 if any(router_ref.group(1) in str(d.get("router", ""))
                        for d in _dict_rows(v.get("dissent")))), None)
    if reference is not None and not explicit_classify \
            and not pasted_issue:
        return answer("explain", _explain_verdict(reference),
                      "referenced quorum verdict in this conversation")
    if not explicit_classify and re.search(r"\bwho dissented\b", low):
        dissenters = [
            f"verdict {i + 1}: " + ", ".join(
                f"{d.get('router')} voted {d.get('category')}"
                for d in _dict_rows(v.get("dissent")))
            for i, v in enumerate(verdicts)
            if _dict_rows(v.get("dissent"))]
        reply = ("Dissent preserved: " + "; ".join(dissenters) + "."
                 ) if dissenters else (
            "No dissent in this conversation yet; every verdict so far "
            "was unanimous or single router.")
        return answer("dissent", reply, "conversation verdicts")
    if not explicit_classify and re.search(r"\bwhat label\b", low) \
            and verdicts:
        verdict = verdicts[-1]
        report = verdict.get("report")
        labels = report.get("suggested_labels") \
            if isinstance(report, dict) else None
        if isinstance(labels, str):
            labels = [labels]
        elif isinstance(labels, list):
            labels = [str(label) for label in labels if label]
        else:
            labels = []
        correction_list = _corrections(history)
        if correction_list and correction_list[-1].get("verdict_index") \
                == len(verdicts) \
                and correction_list[-1].get("to_category"):
            held_label = correction_list[-1]["to_category"]
            source = "your recorded correction"
        else:
            held_label = ", ".join(labels) if labels else \
                verdict.get("consensus_category")
            source = "the quorum verdict"
        return answer(
            "label",
            f"Held label from {source}: {held_label}. It is proposed "
            "only; the approval gate holds the write until a "
            "maintainer approves outside chat.",
            "last quorum verdict and approval gate")
    if not explicit_classify and not pasted_issue:
        if re.search(r"\b(benchmark|accuracy|baseline|recall)\b", low):
            return answer("benchmark", FACTS["benchmark"],
                          "docs/BENCHMARK.md")
        if re.search(r"\b(finding|findings|upstream|issue 805|"
                     r"issue 1230|f21|f22)\b", low):
            return answer("findings", FACTS["findings"], "FINDINGS.md")
        if re.search(r"\b(approve|approval|gate|label it|apply)\b",
                     low) or re.match(
                         r"(?:please\s+)?(?:write|apply)\b", low) \
                or re.search(r"\bwrite\b[^.]*\blabel\b", low):
            return answer("gate", FACTS["gate"], "approval gate proof")
        if re.search(r"\b(route|routes|portal|gemma|groq|gemini|"
                     r"quorum|router)\b", low) \
                and "classify" not in low:
            return answer("routes", FACTS["routes"],
                          "docs/PORTAL_ROUTE.md")
        if re.search(r"\b(remember|memory|already triaged|skip)\b", low):
            return answer("memory", FACTS["memory"],
                          "record stage proof")
    if not explicit_classify and not pasted_issue and re.search(
            r"\b(why|explain|dissent|disagree|consensus)\b", low):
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
    if explicit_classify or len(text) > 80:
        payload = re.sub(r"^(?:please\s+)?classify[:\s]*", "", text,
                         flags=re.I)
        title, _, body = payload.partition("\n")
        item = {"number": 0, "kind": "issue", "title": title.strip()[:200],
                "body_excerpt": body.strip()[:3000], "labels": [],
                "author": "", "created_at": "", "comments": 0}
        if classify_fn is None:
            from .quorum import quorum_classify
            classify_fn = lambda it: quorum_classify(it).public()
        verdict = classify_fn(item)
        if not isinstance(verdict, dict):
            verdict = {"consensus_category": None, "votes": [],
                       "dissent": [], "report": {}}
        return answer("classify", _explain_verdict(verdict),
                      "multi router quorum vote", verdict=verdict)
    return answer("help", HELP, "chat capabilities")
