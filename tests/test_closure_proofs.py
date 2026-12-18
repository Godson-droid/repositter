"""Closure proof guards: real write plan, rollback, endpoint CORS,
callable approval at the hold. No network, no GitHub write."""

import importlib.util
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from repositter import endpoint, github_api, tools, triage
from repositter.schemas import TriageReport
from repositter.triage import ProjectConfig

ROOT = Path(__file__).resolve().parents[1]


def _script_module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_real_write_plan_is_dry_run_and_exact():
    mod = _script_module("real_write_proof")
    plan = mod.plan(2, "documentation")
    assert plan["network_touched"] is False
    assert plan["target"] == "Godson-droid/repositter-scratch#2"
    assert mod.confirm_string(2, "documentation") == (
        "APPROVE Godson-droid/repositter-scratch#2 label documentation"
    )
    assert mod.rollback_string(2, "documentation").startswith("ROLLBACK ")
    with pytest.raises(SystemExit):
        mod.validate_target(2, "wontfix")
    with pytest.raises(SystemExit):
        mod.validate_target(0, "bug")


def test_remove_label_quotes_label_and_uses_delete(monkeypatch):
    calls = []

    def fake_request(method, path, body=None, auth=True):
        calls.append((method, path))
        return 200, [{"name": "bug"}]

    monkeypatch.setattr(github_api, "_request", fake_request)
    out = github_api.remove_label("Godson-droid", "repositter-scratch", 2, "needs info")
    assert calls == [
        ("DELETE", "/repos/Godson-droid/repositter-scratch/issues/2/labels/needs%20info")
    ]
    assert out == {"labels": [{"name": "bug"}]}


def test_endpoint_cors_allows_dashboard_and_localhost_only():
    handler = endpoint.make_handler(
        classify_fn=lambda item, repo="x/y": {"ok": True},
        quorum_fn=lambda item, repo="x/y": {"ok": True},
        chat_fn=lambda message, history: {"ok": True},
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        req = urllib.request.Request(base + "/health", headers={"Origin": "https://godson-droid.github.io"})
        with urllib.request.urlopen(req, timeout=5) as res:
            assert res.headers["Access-Control-Allow-Origin"] == "https://godson-droid.github.io"
            assert json.loads(res.read())["ok"] is True
        req = urllib.request.Request(base + "/health", headers={"Origin": "https://evil.example"})
        with urllib.request.urlopen(req, timeout=5) as res:
            assert res.headers.get("Access-Control-Allow-Origin") is None
        req = urllib.request.Request(
            base + "/classify", method="OPTIONS",
            headers={"Origin": "http://localhost:5173"},
        )
        with urllib.request.urlopen(req, timeout=5) as res:
            assert res.status == 204
            assert res.headers["Access-Control-Allow-Methods"] == "GET, POST, OPTIONS"
    finally:
        server.shutdown()


def _report():
    return TriageReport(
        item_number=2, item_kind="issue", title="t", category="docs",
        priority="low", summary="s", suggested_labels=["documentation"],
        suggested_next_action="hold",
    )


def test_callable_approval_refusal_at_hold_writes_nothing(tmp_path, monkeypatch):
    write_calls = []
    seen = []

    class FakeResult:
        run_id = "held-run"
        text = "held"
        run_state = "completed"
        session_id = "s"
        thread_id = "thread-held"
        metadata = {"respond_kind": "policy_confirmation_prompt", "tool_calls_count": "0"}
        stats = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            pass

        def run(self, prompt, timeout_seconds=None, thread_id=None):
            assert prompt != "yes", "refused approval must never resume"
            return FakeResult()

    monkeypatch.setattr(triage, "Agent", FakeAgent)
    monkeypatch.setattr(
        tools.github_api, "add_labels",
        lambda *a: write_calls.append(a),
    )
    out = triage._propose_write(
        ProjectConfig(owner="Godson-droid", repo="repositter-scratch"),
        object(), tmp_path / "run", [_report()], "sess",
        approve_write=lambda held: seen.append(held["label"]) or False,
    )
    assert out["held"] is True
    assert out["approved"] is False
    assert seen == ["documentation"]
    assert write_calls == []
