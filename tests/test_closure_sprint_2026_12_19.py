"""Closure sprint guards: README first screen, Portal completion mode,
attempt evidence, proxy normalization and approval gated drafts."""
from __future__ import annotations

import io
import json
import threading
import time
import urllib.error
from pathlib import Path

import pytest

from repositter.benchmark import ClassifyOutcome
from repositter.endpoint import EndpointConfig, classify_item, health_payload
from repositter.portal import PortalGemmaClassifier, PortalResult
from repositter.proxy_env import normalize_no_proxy, normalize_proxy_environment
from repositter.schemas import TriageReport

ROOT = Path(__file__).resolve().parents[1]
ITEM = {
    "number": 7,
    "kind": "issue",
    "title": "Crash on startup",
    "body_excerpt": "traceback exception",
    "labels": [],
    "author": "judge",
    "created_at": "",
    "comments": 0,
}


def report(category="bug"):
    return TriageReport(
        item_number=7,
        item_kind="issue",
        title="Crash on startup",
        category=category,
        priority="high",
        summary="Crash",
        suggested_labels=["bug"],
        suggested_next_action="Fix",
    )


class FakeFallback:
    def classify(self, *, item, repo_slug):
        return ClassifyOutcome(
            report=report(),
            seconds=0.01,
            prompt_tokens=1,
            completion_tokens=1,
            model="fake-fallback",
        )


def test_readme_first_screen_carries_judge_decision_evidence():
    readme = (ROOT / "README.md").read_text()
    first_screen = readme[:7000]
    for needle in (
        "Cortensor builders",
        "OpenMinion 0.1.27",
        "Portal Gemma",
        "F9 is the maintainer confirmed finding through merged fix PR 815",
        "F1 duplicates existing issue 1157 and is not confirmed",
        "14 self reported",
        "one approved real write landed",
        "chatcmpl-889",
        "Two external user runs",
        "Pricing is untested",
        "653 collected tests passing",
        "verifier 28/28",
        "live probes 108/108",
    ):
        assert needle in first_screen
    assert len(readme) < 14000
    assert (ROOT / "docs" / "PROJECT_HISTORY.md").exists()


def test_portal_completion_mode_waits_before_fallback_hedge():
    from repositter import endpoint
    assert endpoint._provider_classifier("portal-gemma", 90).max_tokens == 512
    assert endpoint._provider_classifier(
        "portal-gemma", 90, portal_max_tokens=1024).max_tokens == 1024
    assert "under 12 words" in endpoint.PORTAL_COMPLETION_INSTRUCTIONS
    seen_instructions = {}

    class SlowPortal:
        def classify(self, *, instructions, item, repo_slug):
            seen_instructions["value"] = instructions
            time.sleep(0.35)
            return PortalResult(
                report=report(),
                model="gemma4",
                completion_id="chatcmpl-portal",
                attempts=[{"status": 200, "seconds": 0.35}],
            )

    out = classify_item(
        ITEM,
        "o/r",
        portal=SlowPortal(),
        groq=FakeFallback(),
        env={},
        deadline_seconds=2,
        hedge_delay_seconds=0.05,
        prefer_portal_completion=True,
    )
    assert out["winner_route"] == "portal-gemma"
    assert out["portal_completion_requested"] is True
    assert out["portal_completion_achieved"] is True
    assert out["hedge_delay_seconds"] >= 0.35
    assert out["route_attempts"][0]["queue_wait_seconds"] >= 0
    assert out["route_attempts"][0]["started_after_seconds"] <= 0.05
    assert out["route_attempts"][0]["finished_after_seconds"] >= 0.35
    assert "not started" in out["route_attempts"][1]["error"]
    assert seen_instructions["value"] == endpoint.PORTAL_COMPLETION_INSTRUCTIONS


def test_default_hedge_still_records_portal_not_achieved():
    class SlowPortal:
        def classify(self, *, instructions, item, repo_slug):
            time.sleep(0.4)
            raise RuntimeError("late")

    out = classify_item(
        ITEM,
        "o/r",
        portal=SlowPortal(),
        groq=FakeFallback(),
        env={},
        deadline_seconds=2,
        hedge_delay_seconds=0.05,
    )
    assert out["winner_route"] == "groq"
    assert out["portal_completion_requested"] is False
    assert out["portal_completion_achieved"] is False
    assert out["route_attempts"][0]["hedged_out"] is True


def test_portal_queue_timeout_is_recorded_not_hidden():
    entered = threading.Event()
    release = threading.Event()

    class BlockingPortal:
        def classify(self, *, instructions, item, repo_slug):
            entered.set()
            release.wait(timeout=5)
            return PortalResult(report=report(), model="gemma4")

    first_result = {}

    def run_first():
        first_result["out"] = classify_item(
            ITEM,
            "o/r",
            portal=BlockingPortal(),
            groq=FakeFallback(),
            env={},
            deadline_seconds=3,
            hedge_delay_seconds=2,
            portal_queue_wait_seconds=1,
        )

    thread = threading.Thread(target=run_first)
    thread.start()
    assert entered.wait(timeout=2)
    try:
        out = classify_item(
            ITEM,
            "o/r",
            portal=BlockingPortal(),
            groq=FakeFallback(),
            env={},
            deadline_seconds=2,
            hedge_delay_seconds=0.5,
            portal_queue_wait_seconds=0.05,
        )
    finally:
        release.set()
        thread.join(timeout=5)
    assert out["winner_route"] == "groq"
    portal_attempt = out["route_attempts"][0]
    assert portal_attempt["error_code"] == "portal_queue_timeout"
    assert portal_attempt["queue_wait_seconds"] >= 0.04
    assert first_result["out"]["winner_route"] == "portal-gemma"


def test_portal_retry_honours_retry_after_inside_deadline():
    sleeps = []
    calls = {"n": 0}

    def opener(request, timeout):
        calls["n"] += 1
        if calls["n"] == 1:
            raise urllib.error.HTTPError(
                request.full_url,
                503,
                "capacity",
                {"Retry-After": "7", "x-request-id": "req-1"},
                io.BytesIO(json.dumps({
                    "error": {"code": "router_capacity_full"}
                }).encode()),
            )

        class Response:
            status = 200
            headers = {"x-request-id": "req-2"}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({
                    "id": "chatcmpl-ok",
                    "choices": [{
                        "finish_reason": "stop",
                        "message": {"content": json.dumps({
                            "item_number": 7,
                            "item_kind": "issue",
                            "title": "Crash on startup",
                            "category": "bug",
                            "priority": "high",
                            "summary": "Crash",
                            "suggested_labels": ["bug"],
                            "suggested_next_action": "Fix",
                        })},
                    }],
                }).encode()

        return Response()

    classifier = PortalGemmaClassifier(
        api_key="test-key",
        opener=opener,
        sleep=sleeps.append,
        deadline_seconds=60,
    )
    result = classifier.classify(
        instructions="Classify",
        item=ITEM,
        repo_slug="o/r",
    )
    assert result.completion_id == "chatcmpl-ok"
    assert sleeps == [7.0]
    assert result.attempts[0]["retry_after_seconds"] == 7.0
    assert result.attempts[0]["retry_wait_seconds"] == 7.0
    assert result.attempts[0]["seconds"] >= 0
    assert result.attempts[1]["status"] == 200


def test_portal_retry_skips_when_retry_after_consumes_budget():
    calls = {"n": 0}

    def opener(request, timeout):
        calls["n"] += 1
        raise urllib.error.HTTPError(
            request.full_url,
            429,
            "capacity",
            {"Retry-After": "50"},
            io.BytesIO(b'{"error":{"code":"capacity"}}'),
        )

    classifier = PortalGemmaClassifier(
        api_key="test-key",
        opener=opener,
        sleep=lambda seconds: pytest.fail("must not sleep"),
        deadline_seconds=30,
    )
    with pytest.raises(Exception) as caught:
        classifier.classify(
            instructions="Classify",
            item=ITEM,
            repo_slug="o/r",
        )
    assert calls["n"] == 1
    assert "Retry-After leaves less than 25 seconds" in (
        caught.value.attempts[0]["retry_skipped_reason"]
    )


def test_health_exposes_portal_completion_shape_without_secrets():
    config = EndpointConfig.from_env({
        "CORTENSOR_API_KEY": "secret-value",
        "REPOSSITTER_PORTAL_COMPLETION_HEDGE_DELAY_SECONDS": "65",
    })
    payload = health_payload(config)
    assert payload["limits"]["portal_completion_hedge_delay_seconds"] == 65
    assert payload["limits"]["portal_max_concurrent"] == 1
    assert payload["limits"]["portal_completion_max_tokens"] == 768
    assert payload["limits"]["portal_completion_provider_timeout_seconds"] == 88
    assert EndpointConfig.from_env({
        "REPOSSITTER_PORTAL_COMPLETION_MAX_TOKENS": "128"
    }).portal_completion_max_tokens == 512
    render = (ROOT / "render.yaml").read_text()
    assert "REPOSSITTER_PORTAL_COMPLETION_MAX_TOKENS" in render
    assert 'value: "768"' in render
    assert "secret-value" not in json.dumps(payload)


def test_no_proxy_normalizer_preserves_operator_entries():
    assert normalize_no_proxy(
        "example.com,[::1], internal.test, localhost"
    ) == "127.0.0.1,example.com,internal.test,localhost"
    env = {"NO_PROXY": "[::1],example.com"}
    out = normalize_proxy_environment(env)
    assert out["NO_PROXY"] == "localhost,127.0.0.1,example.com"
    assert env["no_proxy"] == out["NO_PROXY"]


def test_external_drafts_stay_approval_gated_and_honest():
    sprint = (ROOT / "docs" / "FINDINGS_CONFIRMATION_SPRINT.md").read_text()
    pilot = (ROOT / "docs" / "BUILDER_WORKFLOW_AND_PILOT.md").read_text()
    assert "It sends nothing" in sprint
    assert "without Godson seeing the exact text" in sprint
    assert "Only F9 is confirmed and merged" in sprint
    assert "two external user runs" in pilot.lower()
    assert "Alex Chernysh is not counted as a user" in pilot
    assert "Nothing below has been sent" in pilot
    assert "Pricing is proposed and" in pilot


def test_quorum_portal_wait_uses_long_grace():
    from repositter.endpoint import quorum_item
    from repositter.quorum import RouterVote

    def slow_portal(item, repo_slug, timeout_seconds=None):
        time.sleep(0.3)
        return RouterVote(router="portal-gemma", model="gemma4", ok=True,
                          category="bug", seconds=0.3,
                          completion_id="chatcmpl-q",
                          attempts=[{"status": 200, "request_id": "req-q"}],
                          status=200, request_id="req-q")

    def fast_gemini(item, repo_slug, timeout_seconds=None):
        return RouterVote(router="gemini", model="gemini", ok=True,
                          category="bug", seconds=0.01)

    out = quorum_item(
        ITEM, "o/r", deadline_seconds=2, env={},
        routers=[("portal-gemma", slow_portal), ("gemini", fast_gemini)],
        prefer_portal_completion=True)
    assert out["portal_completion_requested"] is True
    assert out["quorum_grace_seconds"] == 80.0
    portal_vote = [v for v in out["votes"] if v["router"] == "portal-gemma"][0]
    assert portal_vote["ok"] is True
    assert portal_vote["completion_id"] == "chatcmpl-q"
    assert portal_vote["attempts"][0]["request_id"] == "req-q"

    from repositter import quorum
    seen = {}

    class FakePortal:
        def __init__(self, **kwargs):
            seen["kwargs"] = kwargs

        def classify(self, *, instructions, item, repo_slug):
            seen["instructions"] = instructions
            return PortalResult(
                report=report(), model="gemma4",
                completion_id="chatcmpl-q2",
                attempts=[{"status": 200, "max_tokens": 1024,
                           "request_id": "req-q2"}])

    original = quorum.PortalGemmaClassifier
    quorum.PortalGemmaClassifier = FakePortal
    try:
        routers = quorum.env_routers(
            providers=["portal-gemma"], timeout_seconds=90,
            portal_max_tokens=1024, prefer_portal_completion=True)
        vote = routers[0][1](ITEM, "o/r")
    finally:
        quorum.PortalGemmaClassifier = original
    assert vote.ok is True
    assert seen["kwargs"]["max_tokens"] == 1024
    assert "under 12 words" in seen["instructions"]
    assert seen["kwargs"]["timeout_seconds"] == 88.0


def test_portal_retry_gate_needs_useful_budget():
    calls = {"n": 0}

    def opener(request, timeout):
        calls["n"] += 1
        raise urllib.error.HTTPError(
            request.full_url, 503, "capacity", {"Retry-After": "7"},
            io.BytesIO(b'{"error":{"code":"router_capacity_full"}}'))

    classifier = PortalGemmaClassifier(
        api_key="test-key", opener=opener, sleep=lambda s: None,
        deadline_seconds=20)
    with pytest.raises(Exception):
        classifier.classify(instructions="Classify", item=ITEM, repo_slug="o/r")
    assert calls["n"] == 1


def test_health_exposes_portal_evidence_registry():
    health = health_payload(EndpointConfig.from_env({}))
    assert "last_portal_outcome" in health
    assert "in memory" in health["portal_evidence_registry"]

