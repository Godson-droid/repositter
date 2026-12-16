#!/usr/bin/env python3
"""Live judge demo: real fetch, real Portal health, Portal classify.

One command, no GitHub write, about a minute:

  python3 scripts/live_judge_demo.py [--target owner/repo]
                                     [--require-portal]

Steps, each timed and recorded in runs/run-live-judge-demo/proof.json:

1. Fetch the target repo's open items live from GitHub (read only).
2. Read the public Cortensor Portal health route live (no key) and
   report the gemma4 capacity state.
3. Classify the newest fetched item through the pipeline's Portal
   Gemma route (repositter/portal.py). With CORTENSOR_API_KEY set in
   the environment this is a real Portal inference at max_tokens 512
   (the F21 reasoning floor). Without a key the same code path runs
   against a local Portal-shaped stub that verifies the request
   shape (model alias, max_tokens floor, Authorization header
   present) and returns a labelled stub report; the proof says
   plainly which happened, and no stub output is claimed as Gemma
   judgment. --require-portal makes a missing key a failure.
4. Demonstrate the fallback contract: a stubbed Portal 503 raises
   PortalClassifyError, which is exactly what sends the pipeline to
   the delegated subagent route.

The key, when present, is read from the environment by the portal
module and never printed or written to the proof.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from repositter import tools as triage_tools  # noqa: E402
from repositter.portal import (  # noqa: E402
    PortalClassifyError,
    PortalGemmaClassifier,
    portal_key_present,
)
from repositter.triage import CLASSIFIER_INSTRUCTIONS, RUBRIC_PATH  # noqa: E402

STUB_REPORT = {
    "item_number": 0, "item_kind": "issue", "title": "stub placeholder",
    "category": "other", "priority": "low",
    "summary": "Stub reply proving the Portal request and parse path only. "
               "No model judgment is claimed without a Portal key.",
    "suggested_labels": ["needs info", "invented-label"],
    "suggested_next_action": "Set CORTENSOR_API_KEY and rerun for real Gemma judgment.",
}


class _StubHandler(BaseHTTPRequestHandler):
    seen: dict = {}
    mode = "ok"

    def log_message(self, *_args):
        pass

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        _StubHandler.seen = {
            "path": self.path,
            "model": body.get("model"),
            "max_tokens": body.get("max_tokens"),
            "authorization_present": bool(self.headers.get("Authorization")),
        }
        if _StubHandler.mode == "busy":
            payload = json.dumps({"error": {"code": "blocked_by_gateway"}}).encode()
            self.send_response(503)
        else:
            payload = json.dumps({
                "id": "chatcmpl-stub-demo",
                "choices": [{
                    "finish_reason": "stop",
                    "message": {"content": json.dumps(STUB_REPORT)},
                }],
            }).encode()
            self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def _stub_server(mode: str) -> tuple[ThreadingHTTPServer, str]:
    _StubHandler.mode = mode
    _StubHandler.seen = {}
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StubHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="openminion/openminion")
    parser.add_argument("--require-portal", action="store_true",
                        help="fail unless a real Portal key classify runs")
    parser.add_argument("--out", default="runs/run-live-judge-demo/proof.json")
    args = parser.parse_args()
    owner, repo = args.target.split("/", 1)
    proof: dict = {"demo": "live-judge-demo", "target": args.target, "steps": {}}
    ok = True

    def step(name, fn):
        nonlocal ok
        started = time.time()
        try:
            result = fn()
            proof["steps"][name] = {"ok": True, "seconds": round(time.time() - started, 2), **result}
            print(f"PASS {name} ({proof['steps'][name]['seconds']}s)")
            return result
        except Exception as exc:
            ok = False
            proof["steps"][name] = {"ok": False, "seconds": round(time.time() - started, 2),
                                    "error": f"{type(exc).__name__}: {exc}"}
            print(f"FAIL {name}: {exc}")
            return {}

    def fetch():
        triage_tools.configure(owner, repo)
        triage_tools.fetch_open_items(limit=25)
        items = triage_tools.last_fetch()
        if not items:
            raise RuntimeError("no open items fetched")
        proof["_item"] = items[0]
        return {"fetched_count": len(items), "newest": {
            "number": items[0]["number"], "kind": items[0]["kind"],
            "title": items[0]["title"][:120]}}

    def health():
        req = urllib.request.Request(
            "https://api.cortensor.app/health",
            headers={"User-Agent": "RepoSitter live-judge-demo (no credential)"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode() or "{}")
            status = resp.status
        gemma = next((m for m in payload.get("models") or []
                      if m.get("alias") == "gemma4"), None)
        return {"status": status, "gemma4": gemma}

    step("live_github_fetch", fetch)
    step("live_portal_health", health)
    item = proof.pop("_item", None)

    def classify():
        if item is None:
            raise RuntimeError("no fetched item to classify")
        instructions = CLASSIFIER_INSTRUCTIONS.format(
            rubric=RUBRIC_PATH.read_text(encoding="utf-8"))
        if portal_key_present():
            result = PortalGemmaClassifier().classify(
                instructions=instructions, item=item, repo_slug=args.target)
            return {"route": "portal-gemma-live", "model": result.model,
                    "completion_id": result.completion_id,
                    "attempts": result.attempts,
                    "report": result.report.model_dump()}
        if args.require_portal:
            raise RuntimeError("CORTENSOR_API_KEY is not set")
        server, base = _stub_server("ok")
        try:
            result = PortalGemmaClassifier(
                api_key="stub-demo-key", base_url=base).classify(
                instructions=instructions, item=item, repo_slug=args.target)
        finally:
            server.shutdown()
        seen = dict(_StubHandler.seen)
        assert seen["model"] == "gemma4" and seen["max_tokens"] >= 512
        assert seen["authorization_present"]
        assert result.report.item_number == item["number"]  # identity restamped
        assert "invented-label" not in result.report.suggested_labels
        return {"route": "portal-stub-replay-no-key", "request_shape": seen,
                "attempts": result.attempts,
                "report": result.report.model_dump(),
                "honest_limit": "Stub reply; set CORTENSOR_API_KEY for real Gemma judgment."}

    def fallback():
        server, base = _stub_server("busy")
        try:
            PortalGemmaClassifier(api_key="stub-demo-key", base_url=base).classify(
                instructions="classify", item=item or {"number": 1, "kind": "issue",
                "title": "t"}, repo_slug=args.target)
        except PortalClassifyError as exc:
            return {"portal_status": exc.status,
                    "contract": "PortalClassifyError sends pipeline to subagent fallback"}
        finally:
            server.shutdown()
        raise RuntimeError("stub 503 did not raise PortalClassifyError")

    step("portal_classify", classify)
    step("fallback_contract", fallback)
    proof["ok"] = ok
    proof["portal_key_present"] = portal_key_present()
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    print(f"proof: {out} ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
