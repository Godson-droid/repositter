#!/usr/bin/env python3
"""Deterministic Portal fragility fallback proof. No keys, no network.

Exercises the real hedged ``classify_item`` chain (Portal first, Gemini
hedge) and the real ``PortalGemmaClassifier`` retry logic through opener
injection and provider stubs only:

1. Portal still pending (timeout shaped hang) when the hedge fires:
   Gemini wins, Portal is recorded ``hedged_out`` and never as success.
2. Portal transport timeout on both attempts: Gemini fallback wins.
3. Portal HTTP 429 and HTTP 503 (transient retry at 512, then raise):
   Gemini fallback wins with both Portal attempts preserved.
4. Portal empty reasoning (finish_reason length): retry at 1024 wins.
5. Every provider fails: 502 ``provider_unavailable``, no demo verdict
   substituted even though demo fallback is enabled.
6. Portal success: Portal wins, Gemini never starts.

Production hedge delay is 5s (asserted from EndpointConfig defaults);
the pending case scales it to 0.05s so the proof is fast and
deterministic. Writes
runs/review-closure-2026-12-19/portal-fallback-proof.json and exits
nonzero if any check fails.
"""
from __future__ import annotations

import io
import json
import sys
import threading
import time
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from repositter.benchmark import ClassifyOutcome  # noqa: E402
from repositter.endpoint import (  # noqa: E402
    EndpointConfig, EndpointError, classify_item)
from repositter.portal import PortalGemmaClassifier  # noqa: E402
from repositter.schemas import TriageReport  # noqa: E402

OUT = ROOT / "runs/review-closure-2026-12-19/portal-fallback-proof.json"
ITEM = {"number": 42, "kind": "issue", "title": "Crash on save",
        "author": "a", "created_at": "2026-12-19", "labels": [],
        "comments": 0, "body_excerpt": "It crashes on save."}
REPORT_JSON = json.dumps({
    "item_number": 0, "item_kind": "issue", "title": "x",
    "category": "bug", "priority": "high",
    "summary": "Save crashes. Work is lost.",
    "suggested_labels": ["bug"],
    "suggested_next_action": "Reproduce, then fix."})
STUB_KEY = "stub-credential-not-a-real-key"


def report():
    return TriageReport(
        item_number=42, item_kind="issue", title=ITEM["title"],
        category="bug", priority="high", summary="Save crashes.",
        suggested_labels=["bug"], suggested_next_action="Reproduce.")


class GeminiStub:
    """Fallback provider stub; records calls, optionally fails."""

    def __init__(self, error=None):
        self.calls = 0
        self.started_at = None
        self.error = error

    def classify(self, *, item, repo_slug):
        self.calls += 1
        self.started_at = time.monotonic()
        if self.error is not None:
            raise self.error
        return ClassifyOutcome(
            report=report(), seconds=0.0, prompt_tokens=10,
            completion_tokens=5, model="gemini-stub",
            attempts=[{"status": 200, "stub": True}])


class FakeResponse:
    def __init__(self, payload, status=200):
        self._body = json.dumps(payload).encode()
        self.status = status
        self.headers = {"x-request-id": "stub-request"}

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def portal_payload(content, finish="stop", cid="chatcmpl-stub"):
    return {"id": cid, "choices": [{"finish_reason": finish,
            "message": {"content": content}}]}


def scripted_opener(steps, seen):
    """steps: list of (status, payload) or exception instances."""
    queue = list(steps)

    def opener(request, timeout=None):
        seen.append(json.loads(request.data.decode()))
        step = queue.pop(0)
        if isinstance(step, BaseException):
            raise step
        status, payload = step
        if status != 200:
            raise urllib.error.HTTPError(
                request.full_url, status, "stub", {},
                io.BytesIO(json.dumps(payload).encode()))
        return FakeResponse(payload, status)

    return opener


def portal(steps, seen):
    return PortalGemmaClassifier(
        api_key=STUB_KEY, opener=scripted_opener(steps, seen),
        sleep=lambda _: None)


def case(name, checks, evidence):
    return {"case": name, "ok": all(checks.values()),
            "checks": checks, "evidence": evidence}


def run_proof():
    cases = []

    # Production defaults the scaled cases stand in for.
    defaults_ok = (
        EndpointConfig().classify_hedge_delay_seconds == 5.0
        and EndpointConfig.from_env({}).classify_hedge_delay_seconds == 5.0
        and EndpointConfig().classify_deadline_seconds == 90.0)

    # 1. Portal pending past the hedge (timeout shaped): Gemini wins,
    #    Portal hedged_out, never Portal success.
    release = threading.Event()
    portal_started = {}

    def hanging_opener(request, timeout=None):
        portal_started["at"] = time.monotonic()
        release.wait(timeout=5)
        return FakeResponse(portal_payload(REPORT_JSON, cid="late"))

    gemini = GeminiStub()
    try:
        out = classify_item(
            ITEM, "o/r", env={}, deadline_seconds=5,
            hedge_delay_seconds=0.05,
            providers=[("portal-gemma", PortalGemmaClassifier(
                            api_key=STUB_KEY, opener=hanging_opener,
                            sleep=lambda _: None)),
                       ("gemini", gemini)])
    finally:
        release.set()
    attempt = out["route_attempts"][0]
    cases.append(case("portal_pending_timeout_gemini_hedged_win", {
        "production_hedge_default_5s": defaults_ok,
        "winner_is_gemini": out["winner_route"] == "gemini"
            and out["route"] == "gemini",
        "fallback_used": out["fallback_used"] is True,
        "hedged": out["hedged"] is True,
        "portal_hedged_out": attempt.get("hedged_out") is True,
        "portal_not_success": attempt["ok"] is False,
        "portal_not_dissent": "not counted as success or dissent"
            in attempt["error"],
        "gemini_started_after_portal": gemini.started_at is not None
            and portal_started.get("at") is not None
            and gemini.started_at >= portal_started["at"],
        "live_not_demo": out["live"] is True and out["demo"] is False,
    }, {"winner_route": out["winner_route"],
        "hedge_delay_seconds_scaled": out["hedge_delay_seconds"],
        "route_attempts": out["route_attempts"]}))

    # 2. Portal transport timeout twice (one transient retry): fallback.
    seen = []
    gemini = GeminiStub()
    out = classify_item(
        ITEM, "o/r", env={}, deadline_seconds=5, hedge_delay_seconds=5,
        providers=[("portal-gemma", portal(
                        [TimeoutError("timed out"),
                         TimeoutError("timed out")], seen)),
                   ("gemini", gemini)])
    nested = out["route_attempts"][0].get("attempts", [])
    cases.append(case("portal_transport_timeout_exhausted_fallback", {
        "winner_is_gemini": out["winner_route"] == "gemini",
        "portal_attempted_twice": len(seen) == 2,
        "both_timeouts_recorded": [a.get("error_code") for a in nested]
            == ["timeout", "timeout"],
        "transient_retry_marked": nested[0].get("transient_retry") is True,
        "portal_not_success": out["route_attempts"][0]["ok"] is False,
        "fallback_from_portal": [a["route"] for a in out["fallback_from"]]
            == ["portal-gemma"],
    }, {"winner_route": out["winner_route"],
        "route_attempts": out["route_attempts"]}))

    # 3. Portal 429 / 503: transient retry at 512, then Gemini fallback.
    for status in (429, 503):
        seen = []
        gemini = GeminiStub()
        err = {"error": {"code": "blocked_by_gateway"}}
        out = classify_item(
            ITEM, "o/r", env={}, deadline_seconds=5, hedge_delay_seconds=5,
            providers=[("portal-gemma", portal(
                            [(status, err), (status, err)], seen)),
                       ("gemini", gemini)])
        nested = out["route_attempts"][0].get("attempts", [])
        cases.append(case(f"portal_http_{status}_gemini_fallback", {
            "winner_is_gemini": out["winner_route"] == "gemini",
            "fallback_used": out["fallback_used"] is True,
            "portal_status_preserved":
                out["route_attempts"][0].get("status") == status,
            "both_attempts_recorded":
                [a.get("status") for a in nested] == [status, status],
            "retry_same_512_budget":
                [s["max_tokens"] for s in seen] == [512, 512],
            "transient_retry_marked":
                nested[0].get("transient_retry") is True,
            "portal_not_success": out["route_attempts"][0]["ok"] is False,
        }, {"winner_route": out["winner_route"],
            "route_attempts": out["route_attempts"]}))

    # 4. Empty reasoning at 512 retries once at 1024 and Portal wins.
    seen = []
    gemini = GeminiStub()
    out = classify_item(
        ITEM, "o/r", env={}, deadline_seconds=5, hedge_delay_seconds=5,
        providers=[("portal-gemma", portal([
                        (200, portal_payload("", finish="length",
                                             cid="chatcmpl-empty")),
                        (200, portal_payload(REPORT_JSON,
                                             cid="chatcmpl-1024"))], seen)),
                   ("gemini", gemini)])
    nested = out["route_attempts"][0].get("attempts", [])
    cases.append(case("portal_empty_reasoning_retry_1024", {
        "winner_is_portal": out["winner_route"] == "portal-gemma",
        "budgets_512_then_1024":
            [s["max_tokens"] for s in seen] == [512, 1024],
        "first_finish_reason_length":
            nested[0].get("finish_reason") == "length",
        "first_content_empty": nested[0].get("content_chars") == 0,
        "completion_id_from_retry":
            out.get("completion_id") == "chatcmpl-1024",
        "gemini_never_called": gemini.calls == 0,
        "fallback_not_used": out["fallback_used"] is False,
    }, {"winner_route": out["winner_route"],
        "completion_id": out.get("completion_id"),
        "route_attempts": out["route_attempts"]}))

    # 5. All providers fail: provider_unavailable, no demo substitute,
    #    even with demo_fallback explicitly enabled.
    seen = []
    err = {"error": {"code": "blocked_by_gateway"}}
    try:
        classify_item(
            ITEM, "o/r", env={}, deadline_seconds=5, hedge_delay_seconds=5,
            demo_fallback=True,
            providers=[("portal-gemma", portal(
                            [(503, err), (503, err)], seen)),
                       ("gemini", GeminiStub(
                            error=RuntimeError("gemini HTTP 503"))),
                       ("groq", GeminiStub(
                            error=RuntimeError("groq HTTP 429")))])
        raised = None
    except EndpointError as exc:
        raised = exc
    attempts = raised.detail.get("route_attempts", []) if raised else []
    cases.append(case("all_providers_fail_provider_unavailable", {
        "raised": raised is not None,
        "status_502": raised is not None and raised.status == 502,
        "code_provider_unavailable":
            raised is not None and raised.code == "provider_unavailable",
        "no_demo_substitute_in_message": raised is not None
            and "No demo verdict was substituted" in str(raised),
        "no_report_or_demo_route": raised is not None
            and "report" not in raised.detail
            and all(a["route"] != "demo-heuristic" for a in attempts),
        "all_attempts_recorded":
            [a["route"] for a in attempts]
            == ["portal-gemma", "gemini", "groq"]
            and all(a["ok"] is False for a in attempts),
    }, {"status": raised.status if raised else None,
        "code": raised.code if raised else None,
        "message": str(raised) if raised else None,
        "route_attempts": attempts}))

    # 6. Portal success path: Portal wins, Gemini never starts.
    seen = []
    gemini = GeminiStub()
    out = classify_item(
        ITEM, "o/r", env={}, deadline_seconds=5, hedge_delay_seconds=5,
        providers=[("portal-gemma", portal([
                        (200, portal_payload(REPORT_JSON,
                                             cid="chatcmpl-portal"))], seen)),
                   ("gemini", gemini)])
    cases.append(case("portal_success_path", {
        "winner_is_portal": out["winner_route"] == "portal-gemma"
            and out["route"] == "portal-gemma",
        "model_gemma4": out.get("model") == "gemma4",
        "completion_id_preserved":
            out.get("completion_id") == "chatcmpl-portal",
        "single_512_attempt": [s["max_tokens"] for s in seen] == [512],
        "fallback_not_used": out["fallback_used"] is False,
        "gemini_never_called": gemini.calls == 0,
        "gemini_not_started_hedged_out":
            out["route_attempts"][1].get("hedged_out") is True
            and "not started" in out["route_attempts"][1]["error"],
        "live_not_demo": out["live"] is True and out["demo"] is False,
    }, {"winner_route": out["winner_route"],
        "completion_id": out.get("completion_id"),
        "route_attempts": out["route_attempts"]}))

    proof = {
        "proof": "portal-fallback-proof",
        "date": "2026-12-19",
        "deterministic": True,
        "network": False,
        "real_keys_used": False,
        "method": "opener injection into PortalGemmaClassifier plus "
                  "provider stubs into hedged classify_item; production "
                  "hedge 5s scaled to 0.05s only in the pending case",
        "production_defaults": {
            "classify_hedge_delay_seconds": 5.0,
            "classify_deadline_seconds": 90.0,
            "portal_max_tokens_floor": 512,
            "portal_retry_max_tokens": 1024,
        },
        "cases": cases,
        "passed": sum(1 for c in cases if c["ok"]),
        "total": len(cases),
    }
    proof["ok"] = proof["passed"] == proof["total"]
    assert STUB_KEY not in json.dumps(proof)
    return proof


def main():
    proof = run_proof()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(proof, indent=2) + "\n")
    for c in proof["cases"]:
        print(f"{'PASS' if c['ok'] else 'FAIL'} {c['case']}")
    print(f"{proof['passed']}/{proof['total']} cases passed -> {OUT}")
    return 0 if proof["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
