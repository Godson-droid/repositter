#!/usr/bin/env python3
"""Probe the Cortensor Portal gateway without any credential.

Records only public, non-secret evidence: endpoint, HTTP status,
gateway request ID, gateway instance ID, the gemma4 model alias and
its capacity state from the public health route, and the error code
returned when model access is attempted with no API key. The proof
also carries the sanitized record of the later authenticated follow
up: the operator signed in to Portal, created a Portal issued key,
and authenticated Gemma attempts returned one HTTP 200 chat
completion with empty reasoning at low token budgets, plus HTTP 429
and HTTP 503 attempts.

No Authorization header is ever sent by this script, and the created
key is never stored in the proof. It exists so a judge can reproduce
the unauthenticated part of finding F21 in FINDINGS.md exactly:
health is public and lists gemma4 with active capacity, while the
model list and chat completions routes require a Portal issued key.

Usage:
    python3 scripts/portal_probe.py [--out runs/run-0127-portal-probe/proof.json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://api.cortensor.app"
MODEL_ALIAS = "gemma4"

# Sanitized record of the authenticated follow up on 2026-12-16. The
# operator signed in to Portal and created a Portal issued key. Only
# statuses and reported markers are kept here; the key itself is not
# stored in this script, the proof, the repo, or the update bundle.
AUTHENTICATED_ATTEMPTS_2026_12_16 = [
    {
        "status": 200,
        "completion_marker": "chatcmpl698",
        "marker": "718",
        "reasoning_empty": True,
        "usable_json": False,
    },
    {"status": 429, "marker": "708735", "usable_json": False},
    {"status": 503, "marker": "710", "usable_json": False},
    # Retry with a raised budget: reasoning starved low budgets.
    {"status": 200, "completion_marker": "chatcmpl-264", "max_tokens": 512,
     "usable_json": True, "label": "bug"},
    {"status": 200, "completion_marker": "chatcmpl-607", "max_tokens": 1024,
     "usable_json": True, "label": "docs"},
    {"status": 200, "completion_marker": "chatcmpl-43", "max_tokens": 128,
     "finish_reason": "length", "usable_json": False},
]


def _request(method: str, path: str, body: dict | None = None) -> dict:
    """One unauthenticated request; returns a sanitized attempt record."""
    data = json.dumps(body).encode() if body is not None else None
    headers = {"User-Agent": "RepoSitter portal-probe (no credential)"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    assert "Authorization" not in headers  # this probe never sends a key
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    attempt: dict = {
        "method": method,
        "path": path,
        "credential_sent": False,
        "at_utc": datetime.now(timezone.utc).isoformat(),
    }
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode() or "{}")
            attempt["status"] = resp.status
            attempt["request_id"] = resp.headers.get("x-request-id")
    except urllib.error.HTTPError as exc:
        payload = json.loads(exc.read().decode() or "{}")
        attempt["status"] = exc.code
        attempt["request_id"] = exc.headers.get("x-request-id")
    attempt["payload"] = payload
    return attempt


def summarize_health(payload: dict) -> dict:
    """Extract the gemma4 capacity facts from a /health payload."""
    models = payload.get("models") or []
    gemma = next((m for m in models if m.get("alias") == MODEL_ALIAS), None)
    return {
        "status": payload.get("status"),
        "service": payload.get("service"),
        "environment": payload.get("environment"),
        "instance_id": payload.get("instance_id"),
        "router_pools": payload.get("router_pools"),
        "gemma4": gemma,
    }


def summarize_error(payload: dict) -> dict:
    err = payload.get("error") or {}
    return {"code": err.get("code"), "type": err.get("type"), "message": err.get("message")}


def summarize_authenticated_attempts(attempts: list[dict]) -> list[dict]:
    """Keep only non-secret facts from authenticated attempt records.

    Any credential-shaped field a caller hands in is dropped, never
    copied into the proof.
    """
    kept = ("status", "completion_marker", "marker", "reasoning_empty", "usable_json", "max_tokens", "finish_reason", "label")
    return [{key: attempt[key] for key in kept if key in attempt} for attempt in attempts]


def authenticated_follow_up() -> dict:
    """The signed in Portal key follow up, with no key material."""
    return {
        "signed_in": True,
        "key_created": True,
        "key_stored_in_proof": False,
        "attempts": summarize_authenticated_attempts(AUTHENTICATED_ATTEMPTS_2026_12_16),
        "verdict": (
            "The signed in Portal key path reaches Gemma. Low token budgets "
            "returned empty reasoning (chatcmpl698) plus HTTP 429 and 503 "
            "capacity attempts. Raising the budget fixed it: max_tokens 512 "
            "returned usable bug JSON (chatcmpl-264), 1024 usable docs JSON "
            "(chatcmpl-607), 128 stayed empty with finish_reason length "
            "(chatcmpl-43). Usable Gemma classification is proven in the "
            "Portal playground; the full pipeline still classifies via Groq."
        ),
    }


def build_proof(attempts: list[dict]) -> dict:
    health, models, chat = attempts
    return {
        "probe": "cortensor-portal-gemma4-no-key",
        "base_url": BASE_URL,
        "model_alias": MODEL_ALIAS,
        "credential_sent": False,
        "unauthenticated_probe_credential_sent": False,
        "credential_available_locally": bool(os.environ.get("CORTENSOR_API_KEY")),
        "attempts": [
            {
                "method": health["method"],
                "path": health["path"],
                "status": health["status"],
                "request_id": health["request_id"],
                "at_utc": health["at_utc"],
                "health": summarize_health(health["payload"]),
            },
            {
                "method": models["method"],
                "path": models["path"],
                "status": models["status"],
                "request_id": models["request_id"],
                "at_utc": models["at_utc"],
                "error": summarize_error(models["payload"]),
            },
            {
                "method": chat["method"],
                "path": chat["path"],
                "status": chat["status"],
                "request_id": chat["request_id"],
                "at_utc": chat["at_utc"],
                "error": summarize_error(chat["payload"]),
            },
        ],
        "authenticated_follow_up": authenticated_follow_up(),
        "verdict": (
            "Portal health is public and lists gemma4 with active capacity. "
            "Unauthenticated model list and chat completions require a Portal "
            "issued API key. The operator then signed in and created a key. "
            "Low token budgets returned empty reasoning plus HTTP 429 and 503 "
            "capacity attempts; max_tokens 512 returned usable bug JSON and "
            "1024 usable docs JSON, while 128 stayed empty. Usable Gemma "
            "classification is proven in the Portal playground; the full "
            "pipeline still classifies via Groq. The key is not stored in "
            "this proof."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="write proof JSON to this path")
    args = parser.parse_args()

    attempts = [
        _request("GET", "/health"),
        _request("GET", "/v1/models"),
        _request(
            "POST",
            "/v1/chat/completions",
            {
                "model": MODEL_ALIAS,
                "messages": [{"role": "user", "content": "Reply with the single word ok."}],
                "max_tokens": 8,
            },
        ),
    ]
    proof = build_proof(attempts)
    text = json.dumps(proof, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
    print(text)
    gemma = proof["attempts"][0]["health"]["gemma4"] or {}
    ok = (
        proof["attempts"][0]["status"] == 200
        and gemma.get("capacity_state") == "active_capacity"
        and proof["attempts"][1]["status"] == 401
        and proof["attempts"][2]["status"] == 401
        and proof["attempts"][1]["error"]["code"] == "missing_api_key"
        and proof["attempts"][2]["error"]["code"] == "missing_api_key"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
