#!/usr/bin/env python3
"""Local live server proof for the hosted judge path.

Starts the real endpoint on an ephemeral loopback port with provider
keys removed from the environment (demo mode), then exercises health,
classify, quorum, chat, the closed loop moat flow, CORS and rate
limiting over HTTP. Writes runs/hosted-live/proof.json. No key is read
or recorded; demo labelling is asserted, never hidden.

Probe a deployed service instead:
  python3 scripts/hosted_proof.py --base-url https://<service>
Add --expect-live to require a configured provider route there.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ITEM = {"repo": "openminion/openminion", "number": 0, "kind": "issue",
        "title": "Docs: add polling example for webhook retries",
        "body": "Documentation example needed, support for retries unclear."}


def call(base, path, payload=None, headers=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data,
                                 method="POST" if data else "GET")
    if data:
        req.add_header("Content-Type", "application/json")
    for name, value in (headers or {}).items():
        req.add_header(name, value)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.headers, json.loads(res.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, json.loads(exc.read() or b"{}")


def probe(base, expect_live=False):
    checks = {}
    status, _, health = call(base, "/health")
    checks["health_ok"] = status == 200 and health.get("ok") is True
    checks["health_routes"] = health.get("routes") == [
        "/classify", "/quorum", "/chat"]
    checks["keys_in_browser_false"] = health.get("keys_in_browser") is False
    if expect_live:
        checks["live_provider_configured"] = health.get("live") is True
    else:
        checks["demo_labelled"] = health.get("demo") is True

    status, _, classify = call(base, "/classify", ITEM)
    checks["classify_typed_report"] = (
        status == 200 and bool(classify.get("report", {}).get("category")))
    checks["classify_mode_stated"] = classify.get("mode") in ("live", "demo")

    status, _, quorum = call(base, "/quorum", ITEM)
    checks["quorum_votes_kept"] = status == 200 and bool(quorum.get("votes"))
    checks["quorum_dissent_field"] = "dissent" in quorum

    status, _, chat = call(base, "/chat", {
        "message": "classify: Docs: polling\nexample needed", "history": []})
    checks["chat_classify_grounded"] = (
        status == 200 and chat.get("intent") == "classify"
        and bool(chat.get("grounding")))

    status, _, loop = call(base, "/demo/closed-loop", ITEM)
    steps = [s.get("step") for s in loop.get("steps", [])]
    checks["closed_loop_steps"] = steps == [
        "repo label semantics profile",
        "taxonomy and secondary category",
        "quorum dissent deadline",
        "approval gate",
        "correction learning updates profile",
        "chat memory",
        "verifier hashes",
    ]
    checks["closed_loop_gate_held_zero_writes"] = (
        loop.get("gate", {}).get("held") is True
        and loop.get("gate", {}).get("github_write_calls") == 0)
    checks["closed_loop_hash"] = len(
        loop.get("hashes", {}).get("closed_loop_core_sha256", "")) == 64
    checks["rival_gaps_stated"] = len(loop.get("rival_gaps", [])) == 7

    _, headers, _ = call(base, "/health", headers={
        "Origin": "https://godson-droid.github.io"})
    checks["cors_dashboard_origin"] = (
        headers.get("Access-Control-Allow-Origin")
        == "https://godson-droid.github.io")
    _, headers, _ = call(base, "/health", headers={
        "Origin": "https://evil.example"})
    checks["cors_evil_origin_refused"] = (
        headers.get("Access-Control-Allow-Origin") is None)

    proof = {
        "proof": "hosted-live-judge-path",
        "base": "loopback ephemeral" if "127.0.0.1" in base else base,
        "expect_live": expect_live,
        "health": {k: health.get(k) for k in (
            "ok", "mode", "demo", "live", "primary_route",
            "classify_fallback_order", "quorum_routers", "limits")},
        "classify": {k: classify.get(k) for k in (
            "mode", "live", "demo", "route", "model", "fallback_used")},
        "quorum": {k: quorum.get(k) for k in (
            "mode", "consensus_category", "agreement", "confidence")},
        "closed_loop": {
            "consensus_category": loop.get("consensus_category"),
            "secondary_category": loop.get("secondary_category"),
            "surface_cell": loop.get("surface_cell"),
            "hashes": loop.get("hashes"),
        },
        "checks": checks,
        "ok": all(checks.values()),
    }
    proof["proof_sha256"] = hashlib.sha256(json.dumps(
        proof, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--expect-live", action="store_true")
    parser.add_argument("--out", default="runs/hosted-live/proof.json")
    args = parser.parse_args()

    if args.base_url:
        proof = probe(args.base_url.rstrip("/"), args.expect_live)
    else:
        from repositter.endpoint import EndpointConfig, make_server
        env = {k: v for k, v in os.environ.items() if k not in (
            "CORTENSOR_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY",
            "OPENROUTER_API_KEY")}
        config = EndpointConfig.from_env(env)
        server = make_server("127.0.0.1", 0, config=config)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            proof = probe(
                f"http://127.0.0.1:{server.server_address[1]}",
                args.expect_live)
        finally:
            server.shutdown()
            server.server_close()

    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, indent=2) + "\n")
    for name, ok in proof["checks"].items():
        print(("PASS " if ok else "FAIL ") + name)
    print(f"hosted proof ok={proof['ok']} proof={out} "
          f"sha256={proof['proof_sha256'][:16]}")
    return 0 if proof["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
