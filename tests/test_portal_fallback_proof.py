"""Portal fragility fallback gaps: Gemini hedge, 429/503, all fail.

Deterministic, opener injection and stubs only, no key, no network.
Complements the Groq hedge and Portal unit retry tests elsewhere by
covering the Gemini route specifically and the proof artifact itself.
"""
import importlib.util
import json
import threading
from pathlib import Path

import pytest

from repositter.endpoint import EndpointError, classify_item
from repositter.portal import PortalGemmaClassifier

ROOT = Path(__file__).resolve().parents[1]


def _proof_module():
    spec = importlib.util.spec_from_file_location(
        "portal_fallback_proof", ROOT / "scripts/portal_fallback_proof.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


proof = _proof_module()


def test_portal_pending_gemini_hedged_win_not_portal_success():
    release = threading.Event()

    def hanging(request, timeout=None):
        release.wait(timeout=5)
        return proof.FakeResponse(
            proof.portal_payload(proof.REPORT_JSON, cid="late"))

    try:
        out = classify_item(
            proof.ITEM, "o/r", env={}, deadline_seconds=5,
            hedge_delay_seconds=0.05,
            providers=[("portal-gemma", PortalGemmaClassifier(
                            api_key=proof.STUB_KEY, opener=hanging,
                            sleep=lambda _: None)),
                       ("gemini", proof.GeminiStub())])
    finally:
        release.set()
    assert out["winner_route"] == "gemini" and out["route"] == "gemini"
    assert out["fallback_used"] is True and out["demo"] is False
    portal_attempt = out["route_attempts"][0]
    assert portal_attempt["ok"] is False
    assert portal_attempt["hedged_out"] is True
    assert "not counted as success or dissent" in portal_attempt["error"]


@pytest.mark.parametrize("status", [429, 503])
def test_portal_capacity_status_falls_back_to_gemini(status):
    seen = []
    err = {"error": {"code": "blocked_by_gateway"}}
    out = classify_item(
        proof.ITEM, "o/r", env={}, deadline_seconds=5,
        hedge_delay_seconds=5,
        providers=[("portal-gemma",
                    proof.portal([(status, err), (status, err)], seen)),
                   ("gemini", proof.GeminiStub())])
    assert out["winner_route"] == "gemini"
    assert [s["max_tokens"] for s in seen] == [512, 512]
    nested = out["route_attempts"][0]["attempts"]
    assert [a["status"] for a in nested] == [status, status]
    assert nested[0]["transient_retry"] is True
    assert [a["route"] for a in out["fallback_from"]] == ["portal-gemma"]


def test_all_providers_fail_provider_unavailable_no_demo():
    seen = []
    err = {"error": {"code": "blocked_by_gateway"}}
    with pytest.raises(EndpointError) as caught:
        classify_item(
            proof.ITEM, "o/r", env={}, deadline_seconds=5,
            hedge_delay_seconds=5, demo_fallback=True,
            providers=[("portal-gemma",
                        proof.portal([(503, err), (503, err)], seen)),
                       ("gemini", proof.GeminiStub(
                           error=RuntimeError("gemini HTTP 503")))])
    assert caught.value.status == 502
    assert caught.value.code == "provider_unavailable"
    assert "No demo verdict was substituted" in str(caught.value)
    attempts = caught.value.detail["route_attempts"]
    assert [a["route"] for a in attempts] == ["portal-gemma", "gemini"]
    assert all(a["route"] != "demo-heuristic" for a in attempts)


def test_portal_fallback_proof_script_and_artifact_all_pass():
    result = proof.run_proof()
    assert result["ok"] is True
    assert result["passed"] == result["total"] == 7
    assert result["network"] is False
    assert result["real_keys_used"] is False
    names = [c["case"] for c in result["cases"]]
    assert names == [
        "portal_pending_timeout_gemini_hedged_win",
        "portal_transport_timeout_exhausted_fallback",
        "portal_http_429_gemini_fallback",
        "portal_http_503_gemini_fallback",
        "portal_empty_reasoning_retry_1024",
        "all_providers_fail_provider_unavailable",
        "portal_success_path",
    ]
    artifact = json.loads(
        (ROOT / "runs/review-closure-2026-12-19"
         / "portal-fallback-proof.json").read_text())
    assert artifact["ok"] is True
    assert [c["case"] for c in artifact["cases"]] == names
    assert all(c["ok"] for c in artifact["cases"])
    assert proof.STUB_KEY not in json.dumps(artifact)
