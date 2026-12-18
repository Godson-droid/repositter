#!/usr/bin/env python3
"""Mock live scenario matrix for the Portal classify route.

Every Portal failure shape from F21/F22, exercised against a local
stub with the real pipeline code: success, empty reasoning retry,
capacity 429/503 transient retry then fallback, invalid JSON fallback, missing key, and
label drift filtering. Writes runs/scenario-matrix/proof.json.
No network, no key, no GitHub write.
"""
from __future__ import annotations
import io, json, sys, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from repositter.portal import PortalClassifyError, PortalGemmaClassifier  # noqa: E402

ITEM = {"number": 42, "kind": "issue", "title": "Crash on save", "author": "a",
        "created_at": "2026-12-16", "labels": [], "comments": 0,
        "body_excerpt": "It crashes."}
REPORT = {"item_number": 0, "item_kind": "issue", "title": "x", "category": "bug",
          "priority": "high", "summary": "Save crashes. Work is lost.",
          "suggested_labels": ["invented", "needs info"],
          "suggested_next_action": "Reproduce."}

def payload(content, finish="stop"):
    return {"id": "chatcmpl-matrix", "choices": [
        {"finish_reason": finish, "message": {"content": content}}]}

def opener(responses, seen):
    def _open(request, timeout=None):
        seen.append(json.loads(request.data.decode()))
        status, body = responses.pop(0)
        raw = json.dumps(body).encode()
        if status >= 400:
            raise urllib.error.HTTPError(request.full_url, status, "err",
                                         {"x-request-id": "gw-matrix"}, io.BytesIO(raw))
        class Resp:
            headers = {"x-request-id": "gw-matrix"}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return raw
        Resp.status = status
        return Resp()
    return _open

SCENARIOS = [
    ("portal_ok_512", [(200, payload(json.dumps(REPORT)))], "portal-gemma"),
    ("empty_reasoning_retry_1024",
     [(200, payload("", "length")), (200, payload(json.dumps(REPORT)))], "portal-gemma"),
    ("capacity_429_retry_then_fallback",
     [(429, {"error": {"code": "blocked_by_gateway"}}),
      (429, {"error": {"code": "blocked_by_gateway"}})], "fallback"),
    ("capacity_503_retry_then_fallback",
     [(503, {"error": {"code": "blocked_by_gateway"}}),
      (503, {"error": {"code": "blocked_by_gateway"}})], "fallback"),
    ("invalid_json_fallback",
     [(200, payload("not json")), (200, payload("still not json"))], "fallback"),
    ("schema_invalid_fallback",
     [(200, payload(json.dumps({"category": "nope"}))),
      (200, payload(json.dumps({"category": "nope"})))], "fallback"),
]

def run_matrix() -> dict:
    rows = []
    for name, responses, expected in SCENARIOS:
        seen = []
        clf = PortalGemmaClassifier(api_key="matrix-stub", opener=opener(list(responses), seen), sleep=lambda _: None)
        try:
            result = clf.classify(instructions="rubric", item=ITEM, repo_slug="o/r")
            outcome, detail = "portal-gemma", {
                "labels": result.report.suggested_labels,
                "budgets": [s["max_tokens"] for s in seen]}
        except PortalClassifyError as exc:
            outcome, detail = "fallback", {"status": exc.status,
                                           "budgets": [s["max_tokens"] for s in seen]}
        rows.append({"scenario": name, "expected": expected, "outcome": outcome,
                     "ok": outcome == expected, **detail})
    # Missing key: route must refuse before any request.
    try:
        PortalGemmaClassifier(api_key="").classify(
            instructions="r", item=ITEM, repo_slug="o/r")
        rows.append({"scenario": "missing_key_fallback", "expected": "fallback",
                     "outcome": "portal-gemma", "ok": False})
    except PortalClassifyError:
        rows.append({"scenario": "missing_key_fallback", "expected": "fallback",
                     "outcome": "fallback", "ok": True})
    return {"matrix": "portal-classify-mock-live", "rows": rows,
            "ok": all(r["ok"] for r in rows)}

def main() -> int:
    proof = run_matrix()
    for row in proof["rows"]:
        print(("PASS " if row["ok"] else "FAIL ") + row["scenario"]
              + f" -> {row['outcome']}")
    out = ROOT / "runs/scenario-matrix/proof.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, indent=2) + "\n")
    print(f"{sum(r['ok'] for r in proof['rows'])}/{len(proof['rows'])} scenarios passed")
    return 0 if proof["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
