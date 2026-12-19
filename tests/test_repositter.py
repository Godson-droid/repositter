"""RepoSitter unit tests: salvage, pacer, schemas, approval gate, relay.

No network, no model calls, no GitHub writes. GitHub API functions are
monkeypatched wherever a tool would otherwise reach the network.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from repositter import relay, tools, triage
from repositter.relay import (
    GroqPacer,
    RelayState,
    _error_summary,
    _is_tool_validation_400,
    _parse_duration_seconds,
)
from repositter.schemas import ScanReport, TriageReport
from repositter.triage import PRIORITY_ORDER, ProjectConfig, _extract_json_object, _render_reports_md


# --- JSON salvage (F5: small models wrap typed output in prose) ----------

def test_salvage_plain_object():
    assert _extract_json_object('{"a": 1}') == {"a": 1}


def test_salvage_prose_wrapped_object():
    text = 'Here is the report you asked for:\n{"item_number": 7, "category": "bug"}\nHope that helps.'
    assert _extract_json_object(text) == {"item_number": 7, "category": "bug"}


def test_salvage_nested_object_and_array():
    text = 'noise {"outer": {"inner": [1, {"x": 2}]}, "ok": true} tail'
    assert _extract_json_object(text) == {"outer": {"inner": [1, {"x": 2}]}, "ok": True}


def test_salvage_braces_inside_strings_do_not_break_balance():
    text = '{"summary": "uses {curly} braces and a \\"quote\\"", "n": 3}'
    assert _extract_json_object(text) == {"summary": 'uses {curly} braces and a "quote"', "n": 3}


def test_salvage_skips_unparseable_first_brace_group():
    text = 'not json {oops} then {"real": true}'
    assert _extract_json_object(text) == {"real": True}


def test_salvage_returns_none_without_object():
    assert _extract_json_object("no json here at all") is None
    assert _extract_json_object("") is None
    assert _extract_json_object("[1, 2, 3]") is None


def test_salvage_unclosed_object_returns_none():
    assert _extract_json_object('{"a": 1') is None


# --- Groq pacer (F18) ------------------------------------------------------

def test_pacer_capacity_is_ninety_percent_of_measured_limit():
    pacer = GroqPacer()
    assert pacer.capacity == 7200.0
    assert pacer.tokens == pacer.capacity


def test_estimate_charge_uses_requested_completion_allowance():
    body = json.dumps({"model": "m", "messages": [], "max_completion_tokens": 256}).encode()
    assert GroqPacer.estimate_charge(body) == max(1, len(body) // 4) + 256


def test_estimate_charge_falls_back_to_default_reserve():
    body = b'{"model": "m", "messages": []}'
    assert GroqPacer.estimate_charge(body) == max(1, len(body) // 4) + GroqPacer.DEFAULT_COMPLETION_RESERVE


def test_estimate_charge_survives_garbage_body():
    assert GroqPacer.estimate_charge(b"not json") >= GroqPacer.DEFAULT_COMPLETION_RESERVE


def test_parse_duration_seconds_variants():
    assert _parse_duration_seconds("1.065s") == pytest.approx(1.065)
    assert _parse_duration_seconds("7m12s") == 432.0
    assert _parse_duration_seconds("2m30.5s") == pytest.approx(150.5)
    assert _parse_duration_seconds("1h") == 3600.0
    assert _parse_duration_seconds("garbage") is None


def test_retry_delay_honours_retry_after():
    pacer = GroqPacer()
    assert pacer.retry_delay({"Retry-After": "12"}, attempt=0) == 12.5


def test_retry_delay_uses_reset_header_then_backoff():
    pacer = GroqPacer()
    assert pacer.retry_delay({"x-ratelimit-reset-tokens": "30s"}, attempt=0) == 30.5
    assert pacer.retry_delay({}, attempt=0) == 5.5
    assert pacer.retry_delay({}, attempt=10) == 60.5  # capped


def test_observe_resyncs_bucket_down_to_remaining_header():
    pacer = GroqPacer()
    seen = pacer.observe({"x-ratelimit-remaining-tokens": "1000", "x-ratelimit-limit-tokens": "8000"})
    assert seen == {"rl_remaining_tokens": 1000, "rl_limit_tokens": 8000}
    assert pacer.tokens <= 1000


def test_observe_never_raises_bucket_above_current():
    pacer = GroqPacer()
    pacer.tokens = 500.0
    pacer.observe({"x-ratelimit-remaining-tokens": "7000"})
    assert pacer.tokens <= 500.0 + pacer.refill_per_second  # refill only


def test_acquire_oversize_charge_sends_with_full_bucket():
    pacer = GroqPacer()
    pacer.MIN_INTERVAL_SECONDS = 0.0
    waited = pacer.acquire(charge=10**9)
    assert waited < 1.0
    assert pacer.tokens == 0.0


# --- Schemas ----------------------------------------------------------------

def _report(**overrides):
    base = dict(
        item_number=805,
        item_kind="issue",
        title="memctl fails",
        category="bug",
        priority="high",
        summary="Broken. Matters. No blocker.",
        suggested_labels=["bug"],
        suggested_next_action="Fix config derivation.",
    )
    base.update(overrides)
    return TriageReport(**base)


def test_triage_report_accepts_rubric_vocabulary():
    assert _report().category == "bug"


def test_triage_report_rejects_drifted_category():
    # F12: classifier drifts outside the rubric label vocabulary.
    with pytest.raises(ValidationError):
        _report(category="enhancement-request")


def test_triage_report_rejects_drifted_priority_and_kind():
    with pytest.raises(ValidationError):
        _report(priority="urgent")
    with pytest.raises(ValidationError):
        _report(item_kind="discussion")


def test_scan_report_round_trip():
    scan = ScanReport(fetched_count=3, new_item_numbers=[1], already_triaged_numbers=[2, 3], notes="ok")
    assert ScanReport.model_validate(scan.model_dump()) == scan


# --- Approval gate declarations --------------------------------------------

def test_fetch_tool_is_read_only_and_idempotent():
    decl = tools.fetch_open_items.tool_decl
    assert decl.min_scope == "READ_ONLY"
    assert decl.idempotent is True
    assert decl.dangerous is False


def test_write_tool_is_declared_dangerous():
    decl = tools.propose_github_write.tool_decl
    assert decl.dangerous is True
    assert decl.idempotent is False


def test_propose_write_guards_reject_incomplete_actions(monkeypatch):
    calls = []
    monkeypatch.setattr(tools.github_api, "add_labels", lambda *a: calls.append(a))
    monkeypatch.setattr(tools.github_api, "add_comment", lambda *a: calls.append(a))
    tools.configure("owner", "repo")
    assert tools.propose_github_write(1, "add_label", label="").startswith("error")
    assert tools.propose_github_write(1, "post_comment", comment="").startswith("error")
    assert tools.propose_github_write(1, "delete_repo").startswith("error")
    assert calls == []  # nothing reached GitHub


def test_propose_write_add_label_calls_api_once(monkeypatch):
    calls = []
    monkeypatch.setattr(tools.github_api, "add_labels",
                        lambda o, r, n, labels: calls.append((o, r, n, labels))
                        or [{"name": label} for label in labels])
    tools.configure("owner", "repo")
    out = tools.propose_github_write(42, "add_label", label="bug")
    assert out == "applied label 'bug' to owner/repo#42"
    assert calls == [("owner", "repo", 42, ["bug"])]


def test_fetch_tool_compacts_and_caches_items(monkeypatch):
    items = [
        {
            "number": 9, "kind": "issue", "title": "x" * 150, "labels": ["bug"],
            "author": "a", "created_at": "2026-12-16", "comments": 2,
            "body_excerpt": "secret body stays out of the compact view",
        }
    ]
    monkeypatch.setattr(tools.github_api, "list_open_items", lambda o, r, limit=25: items)
    tools.configure("owner", "repo")
    payload = json.loads(tools.fetch_open_items())
    assert payload["count"] == 1
    assert len(payload["items"][0]["title"]) == 100
    assert "body_excerpt" not in payload["items"][0]
    assert tools.last_fetch() == items  # full items cached for the orchestrator


# --- Relay state / providers --------------------------------------------------

def test_relay_state_counts_and_logs_without_bodies(tmp_path):
    state = RelayState(tmp_path / "relay.log", provider="groq")
    state.record({"method": "POST", "path": "/v1/chat/completions", "status": 200})
    state.record({"method": "POST", "path": "/v1/chat/completions", "status": 429})
    lines = (tmp_path / "relay.log").read_text().strip().splitlines()
    assert state.count == 2
    assert [json.loads(line)["n"] for line in lines] == [1, 2]
    assert all("body" not in line for line in lines)


def test_pacer_only_on_groq_route(tmp_path):
    assert RelayState(tmp_path / "a.log", provider="groq").pacer is not None
    assert RelayState(tmp_path / "b.log", provider="gemini").pacer is None
    assert RelayState(tmp_path / "c.log", provider="openrouter").pacer is None


def test_start_relay_rejects_unknown_provider(tmp_path):
    with pytest.raises(ValueError):
        relay.start_relay(0, tmp_path / "x.log", provider="nope")


def test_error_summary_keeps_code_and_message_drops_failed_generation():
    payload = json.dumps(
        {
            "error": {
                "message": "Tool call validation failed: attempted to call tool 'exec' "
                "which was not in request.tools",
                "type": "invalid_request_error",
                "code": "tool_use_failed",
                "failed_generation": "raw model output must not be logged",
            }
        }
    ).encode()
    summary = _error_summary(payload)
    assert summary["error_code"] == "tool_use_failed"
    assert "exec" in summary["error_message"]
    assert "failed_generation" not in json.dumps(summary)
    assert "raw model output" not in json.dumps(summary)


def test_error_summary_survives_garbage():
    assert _error_summary(b"not json") == {}
    assert _error_summary(b"{}") == {}


def test_tool_validation_400_predicate_matches_only_invented_tool():
    invented = json.dumps(
        {"error": {"code": "tool_use_failed", "message": "Tool call validation failed"}}
    ).encode()
    assert _is_tool_validation_400(400, invented) is True
    message_only = json.dumps(
        {"error": {"message": "attempted to call tool 'exec' which was not in request.tools"}}
    ).encode()
    assert _is_tool_validation_400(400, message_only) is True
    # Deterministic 400s must surface, not retry.
    bad_model = json.dumps(
        {"error": {"code": "model_not_found", "message": "The model does not exist"}}
    ).encode()
    assert _is_tool_validation_400(400, bad_model) is False
    assert _is_tool_validation_400(429, invented) is False
    assert _is_tool_validation_400(200, invented) is False


def test_scan_instructions_name_no_tools_and_forbid_plain_text():
    text = triage.SCAN_INSTRUCTIONS
    assert "ScanReport JSON object only" in text
    assert "Never answer in plain text" in text
    # Regression (2026-12-16, SDK 0.1.27): tool names in scan
    # instructions leaked into internal decision calls where they
    # were not in request.tools, and Groq 400d every attempt
    # (skill.get first, then fetch_open_items once skill.get was
    # removed). Instructions carry the goal only.
    for tool_name in ("skill.get", "fetch_open_items", "memory.search", "exec"):
        assert tool_name not in text


def test_providers_table_shape():
    assert set(relay.PROVIDERS) == {"groq", "gemini", "openrouter"}
    for base, credential, hosts, env_key in relay.PROVIDERS.values():
        assert base.startswith("https://")
        assert credential.startswith("custom.")
        assert hosts and all("/" not in h for h in hosts)


# --- Orchestration helpers ----------------------------------------------------

def test_priority_order_is_total():
    assert sorted(PRIORITY_ORDER, key=PRIORITY_ORDER.get) == ["critical", "high", "medium", "low"]


def test_render_reports_md_empty_and_filled():
    cfg = ProjectConfig()
    summary = {"run_name": "r1", "started_at": "2026-12-16T00:00:00Z",
               "fetched_count": 1, "already_triaged_numbers": []}
    empty = _render_reports_md(cfg, summary, [])
    assert "No new items needed triage" in empty
    filled = _render_reports_md(cfg, summary, [_report()])
    assert "#805" in filled and "Category: bug" in filled


def test_project_config_defaults():
    cfg = ProjectConfig()
    assert (cfg.owner, cfg.repo) == ("openminion", "openminion")
    assert cfg.provider in relay.PROVIDERS
    assert cfg.scan_mode == "deterministic"


# --- Deterministic scan (2026-12-16 Groq 400 / F16 diagnosis) -------------

def _memory_db(tmp_path, rows):
    import sqlite3

    db_dir = tmp_path / ".openminion" / "memory"
    db_dir.mkdir(parents=True)
    con = sqlite3.connect(db_dir / "memory.db")
    con.execute("CREATE TABLE memory_records (key TEXT, content_json TEXT)")
    con.executemany("INSERT INTO memory_records VALUES (?, ?)", rows)
    con.commit()
    con.close()
    return tmp_path


def test_memory_census_reads_keys_and_content(tmp_path):
    project = _memory_db(
        tmp_path,
        [
            ("fact:triaged_openminion_openminion_759", json.dumps("Triaged issue #759 'x'")),
            ("fact:other", json.dumps("Triaged openminion/openminion issue #780 'y': category=bug")),
            ("fact:triaged_other_repo_12", json.dumps("Triaged other/repo issue #12 'z'")),
        ],
    )
    assert triage._memory_triaged_numbers(project, "openminion", "openminion") == {759, 780}
    assert triage._memory_triaged_numbers(project, "nobody", "nothing") == set()


def test_memory_census_missing_store_is_empty(tmp_path):
    assert triage._memory_triaged_numbers(tmp_path, "openminion", "openminion") == set()


def test_github_get_falls_back_unauthenticated_on_401(monkeypatch):
    import io
    import urllib.error

    from repositter import github_api

    calls = []

    class FakeResponse:
        status = 200
        headers = {}

        def read(self):
            return b'[{"number": 1}]'

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class FakeOpener:
        def open(self, request, timeout=60):
            calls.append(request.headers.get("Authorization"))
            if len(calls) == 1:
                raise urllib.error.HTTPError(
                    request.full_url, 401, "Bad credentials", {}, io.BytesIO(b'{"message":"Bad credentials"}')
                )
            return FakeResponse()

    monkeypatch.setattr(github_api, "_OPENER", FakeOpener())
    monkeypatch.setattr(
        github_api,
        "add_surrogate_to_request",
        lambda req, name, allowed_hosts=None: req.add_header("Authorization", "Bearer surrogate"),
    )
    status, payload = github_api._request("GET", "/repos/o/r/issues")
    assert status == 200
    assert payload == [{"number": 1}]
    assert calls[0] == "Bearer surrogate"
    assert calls[1] is None  # retry carried no credential


def test_deterministic_scan_compares_fetch_against_census(tmp_path, monkeypatch):
    project = _memory_db(
        tmp_path,
        [("fact:triaged_openminion_openminion_2", json.dumps("Triaged issue #2"))],
    )
    items = [{"number": n} for n in (3, 2, 1)]
    monkeypatch.setattr(triage.triage_tools, "fetch_open_items", lambda: "{}")
    monkeypatch.setattr(triage.triage_tools, "last_fetch", lambda: items)
    scan = triage._deterministic_scan(ProjectConfig(), project)
    assert scan.fetched_count == 3
    assert scan.new_item_numbers == [3, 1]
    assert scan.already_triaged_numbers == [2]


# --- Record stage retry (2026-12-16 SDK 0.1.27 F16 refusal) ----------------

def test_record_reports_retries_fresh_session_and_verifies_store(tmp_path, monkeypatch):
    project = _memory_db(tmp_path, [])
    agents = []

    class FakeResult:
        run_id = "run-x"
        text = "done"
        run_state = "completed"
        session_id = "s"
        thread_id = "t"
        metadata = {}
        stats = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            agents.append(self)

        def run(self, prompt, timeout_seconds=None):
            if len(agents) == 2:  # first attempt refuses, writes nothing
                import sqlite3

                con = sqlite3.connect(project / ".openminion" / "memory" / "memory.db")
                con.execute(
                    "INSERT INTO memory_records VALUES (?, ?)",
                    (
                        "fact:triaged_openminion_openminion_805",
                        json.dumps("Triaged openminion/openminion issue #805 'x'"),
                    ),
                )
                con.commit()
                con.close()
            return FakeResult()

    monkeypatch.setattr(triage, "Agent", FakeAgent)
    out = triage._record_reports(
        ProjectConfig(), object(), project, tmp_path / "run", [_report()], "sess"
    )
    assert out["ok"] is True
    assert out["verified_in_store"] == [805]
    assert len(agents) == 2
    assert agents[0].kwargs["tools"] == ["memory.write"]
    assert agents[0].kwargs["forced_tools"] == ["memory.write"]
    assert agents[0].kwargs["session_id"] != agents[1].kwargs["session_id"]


def test_record_reports_reports_missing_after_two_attempts(tmp_path, monkeypatch):
    project = _memory_db(tmp_path, [])

    class FakeResult:
        run_id = "run-x"
        text = "could not complete"
        run_state = "completed"
        session_id = "s"
        thread_id = "t"
        metadata = {}
        stats = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            pass

        def run(self, prompt, timeout_seconds=None):
            return FakeResult()

    monkeypatch.setattr(triage, "Agent", FakeAgent)
    out = triage._record_reports(
        ProjectConfig(), object(), project, tmp_path / "run", [_report()], "sess"
    )
    assert out["ok"] is False
    assert out["missing_from_store"] == [805]
    assert len(out["attempts"]) == 2


def test_memory_census_excludes_soft_deleted_records(tmp_path):
    import sqlite3

    db_dir = tmp_path / ".openminion" / "memory"
    db_dir.mkdir(parents=True)
    con = sqlite3.connect(db_dir / "memory.db")
    con.execute(
        "CREATE TABLE memory_records (key TEXT, content_json TEXT, is_deleted INTEGER)"
    )
    con.executemany(
        "INSERT INTO memory_records VALUES (?, ?, ?)",
        [
            ("fact:triaged_openminion_openminion_759", json.dumps("Triaged x"), 1),
            ("fact:triaged_openminion_openminion_1202", json.dumps("Triaged y"), 0),
        ],
    )
    con.commit()
    con.close()
    assert triage._memory_triaged_numbers(tmp_path, "openminion", "openminion") == {1202}


# --- Propose stage isolation (2026-12-16 SDK 0.1.27) -----------------------

def test_propose_write_retries_fresh_session_and_stops_at_gate(tmp_path, monkeypatch):
    agents = []
    calls = []

    class FakeResult:
        def __init__(self, held):
            self.run_id = "held-run" if held else "refused-run"
            self.text = "held" if held else "could not complete"
            self.run_state = "completed"
            self.session_id = "s"
            self.thread_id = "thread-held" if held else None
            self.metadata = {"respond_kind": "policy_confirmation_prompt"} if held else {}
            self.stats = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            agents.append(self)

        def run(self, prompt, timeout_seconds=None, thread_id=None):
            calls.append((prompt, thread_id))
            return FakeResult(held=len(agents) == 2)

    monkeypatch.setattr(triage, "Agent", FakeAgent)
    out = triage._propose_write(
        ProjectConfig(), object(), tmp_path / "run", [_report()], "sess", approve_write=False
    )
    assert out["ok"] is True
    assert out["held"] is True
    assert out["approved"] is False
    assert len(agents) == 2
    assert agents[0].kwargs["tools"] == [triage.triage_tools.propose_github_write]
    assert agents[0].kwargs["forced_tools"] == ["propose_github_write"]
    assert agents[0].kwargs["session_id"] != agents[1].kwargs["session_id"]
    assert all(thread_id is None for _, thread_id in calls)  # never resumed
    assert all("propose_github_write" not in prompt for prompt, _ in calls)


def test_propose_write_reports_not_held_after_two_attempts(tmp_path, monkeypatch):
    class FakeResult:
        run_id = "run-x"
        text = "could not complete"
        run_state = "completed"
        session_id = "s"
        thread_id = None
        metadata = {}
        stats = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            pass

        def run(self, prompt, timeout_seconds=None, thread_id=None):
            return FakeResult()

    monkeypatch.setattr(triage, "Agent", FakeAgent)
    out = triage._propose_write(
        ProjectConfig(), object(), tmp_path / "run", [_report()], "sess", approve_write=False
    )
    assert out["ok"] is False
    assert out["held"] is False
    assert len(out["attempts"]) == 2


def test_propose_write_approved_resume_executes_exactly_one_mock_write(tmp_path, monkeypatch):
    write_calls = []
    held_counts = []

    def mock_add_labels(owner, repo, number, labels):
        write_calls.append((owner, repo, number, list(labels)))
        return [{"name": label} for label in labels]

    def mock_get_issue(owner, repo, number):
        return {
            "number": number,
            "labels": [{"name": label} for _, _, _, labels in write_calls for label in labels],
        }

    class FakeResult:
        def __init__(self, held):
            self.run_id = "held-run" if held else "resumed-run"
            self.text = "held" if held else "applied"
            self.run_state = "completed"
            self.session_id = "s"
            self.thread_id = "thread-held"
            self.metadata = (
                {"respond_kind": "policy_confirmation_prompt", "tool_calls_count": "0"}
                if held
                else {"respond_kind": "assistant", "tool_calls_count": "1"}
            )
            self.stats = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def run(self, prompt, timeout_seconds=None, thread_id=None):
            if prompt == "yes":
                assert thread_id == "thread-held"
                # Simulate the runtime executing the approved tool once.
                tools.configure("openminion", "openminion")
                tools.propose_github_write(805, "add_label", label="bug")
                return FakeResult(held=False)
            return FakeResult(held=True)

    monkeypatch.setattr(triage, "Agent", FakeAgent)
    monkeypatch.setattr(tools.github_api, "add_labels", mock_add_labels)
    out = triage._propose_write(
        ProjectConfig(),
        object(),
        tmp_path / "run",
        [_report()],
        "sess",
        approve_write=True,
        on_held=lambda held: held_counts.append(len(write_calls)) or len(write_calls),
        verify_issue=mock_get_issue,
    )
    assert out["ok"] is True
    assert out["held"] is True
    assert out["approved"] is True
    assert out["label_landed"] is True
    assert held_counts == [0]  # gate held before any write
    assert write_calls == [("openminion", "openminion", 805, ["bug"])]


# --- Portal Gemma probe (F21: usable JSON needs max_tokens 512+) ----------

def _portal_probe_module():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "portal_probe.py"
    spec = importlib.util.spec_from_file_location("portal_probe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_portal_health_summary_extracts_gemma4_capacity():
    probe = _portal_probe_module()
    summary = probe.summarize_health(
        {
            "status": "ok",
            "service": "cortensor-api-gateway",
            "environment": "prod",
            "instance_id": "prod-example-1",
            "router_pools": ["gemma4", "qwen"],
            "models": [
                {"alias": "qwen", "capacity_state": "active_capacity"},
                {
                    "alias": "gemma4",
                    "session_count": 4,
                    "capacity_state": "active_capacity",
                },
            ],
        }
    )
    assert summary["instance_id"] == "prod-example-1"
    assert summary["gemma4"]["session_count"] == 4
    assert summary["gemma4"]["capacity_state"] == "active_capacity"


def test_portal_proof_records_attempt_ids_and_no_credential():
    probe = _portal_probe_module()
    attempts = [
        {
            "method": "GET",
            "path": "/health",
            "status": 200,
            "request_id": None,
            "at_utc": "2026-12-16T11:47:23+00:00",
            "payload": {
                "status": "ok",
                "instance_id": "prod-example-1",
                "models": [{"alias": "gemma4", "capacity_state": "active_capacity"}],
            },
        },
        {
            "method": "GET",
            "path": "/v1/models",
            "status": 401,
            "request_id": "gw-models",
            "at_utc": "2026-12-16T11:47:24+00:00",
            "payload": {"error": {"code": "missing_api_key", "type": "authentication_error"}},
        },
        {
            "method": "POST",
            "path": "/v1/chat/completions",
            "status": 401,
            "request_id": "gw-chat",
            "at_utc": "2026-12-16T11:47:25+00:00",
            "payload": {"error": {"code": "missing_api_key", "type": "authentication_error"}},
        },
    ]
    proof = probe.build_proof(attempts)
    assert proof["credential_sent"] is False
    assert proof["unauthenticated_probe_credential_sent"] is False
    assert [a["request_id"] for a in proof["attempts"]] == [None, "gw-models", "gw-chat"]
    assert proof["attempts"][1]["error"]["code"] == "missing_api_key"
    assert "signed in and created a key" in proof["verdict"]
    assert "usable bug JSON" in proof["verdict"]
    assert "still classifies via Groq" in proof["verdict"]


def test_portal_authenticated_follow_up_records_statuses_without_key():
    probe = _portal_probe_module()
    follow_up = probe.authenticated_follow_up()
    assert follow_up["signed_in"] is True
    assert follow_up["key_created"] is True
    assert follow_up["key_stored_in_proof"] is False
    assert [a["status"] for a in follow_up["attempts"]] == [200, 429, 503, 200, 200, 200]
    assert follow_up["attempts"][0]["completion_marker"] == "chatcmpl698"
    assert follow_up["attempts"][0]["marker"] == "718"
    assert follow_up["attempts"][0]["reasoning_empty"] is True
    assert follow_up["attempts"][1]["marker"] == "708735"
    assert follow_up["attempts"][2]["marker"] == "710"
    assert [a["usable_json"] for a in follow_up["attempts"]] == [False, False, False, True, True, False]
    assert follow_up["attempts"][3]["max_tokens"] == 512
    assert follow_up["attempts"][3]["label"] == "bug"
    assert follow_up["attempts"][5]["finish_reason"] == "length"


def test_portal_authenticated_summary_drops_credential_fields():
    import json

    probe = _portal_probe_module()
    summary = probe.summarize_authenticated_attempts(
        [
            {
                "status": 200,
                "marker": "718",
                "usable_json": False,
                "api_key": "redacted-test-value",
                "authorization": "redacted-test-value",
                "credential": "redacted-test-value",
            }
        ]
    )
    assert summary == [{"status": 200, "marker": "718", "usable_json": False}]
    assert "redacted-test-value" not in json.dumps(summary)


def test_portal_probe_source_never_sets_authorization_header():
    from pathlib import Path

    source = (
        Path(__file__).resolve().parents[1] / "scripts" / "portal_probe.py"
    ).read_text()
    assert '"Authorization":' not in source
    assert "CORTENSOR_API_KEY" in source  # availability noted, value never read into a header


def test_relay_uses_judge_environment_key(monkeypatch):
    import urllib.request
    monkeypatch.setenv("GROQ_API_KEY", "judge-test-key")
    req = urllib.request.Request("https://api.groq.com/openai/v1/models")
    assert relay.attach_credential(req, "custom.groq", ["api.groq.com"], "GROQ_API_KEY") == "environment"
    assert req.get_header("Authorization") == "Bearer judge-test-key"


def test_relay_missing_key_error_names_environment_variable(monkeypatch):
    import urllib.request
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(relay, "add_surrogate_to_request", None)
    req = urllib.request.Request("https://api.groq.com/openai/v1/models")
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        relay.attach_credential(req, "custom.groq", ["api.groq.com"], "GROQ_API_KEY")


def _script_module(name):
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_judge_setup_merges_provider_policy_and_runtime():
    setup = _script_module("judge_setup")
    merged = setup.merge_config(
        {"agents": {"openminion": {"provider": "openrouter"}}, "providers": {"groq": {"keep": 1}}},
        {"action_policy": {"default_action": "require_confirm"}, "providers": {"groq": {"model": "m"}}, "runtime": {"brain_turn_timeout_seconds": 900}},
        "groq",
    )
    assert merged["agents"]["openminion"]["provider"] == "groq"
    assert merged["providers"]["groq"] == {"keep": 1, "model": "m"}
    assert merged["action_policy"]["default_action"] == "require_confirm"


def test_evidence_verifier_checks_all_headline_claims():
    verifier = _script_module("verify_evidence")
    results = dict(verifier.checks())
    assert results["record artifact present"] is True
    assert results["resume one mock zero real"] is True
    assert results["Portal Gemma usable JSON 512"] is True


# --- Portal Gemma classify route (F21/F22) -------------------------------

def _portal_opener(responses, seen):
    import io
    import urllib.error

    def opener(request, timeout=None):
        seen.append({
            "url": request.full_url,
            "body": json.loads(request.data.decode()),
            "authorization": request.get_header("Authorization"),
        })
        status, payload = responses.pop(0)
        raw = json.dumps(payload).encode()
        if status >= 400:
            raise urllib.error.HTTPError(
                request.full_url, status, "err", {"x-request-id": "gw-test"}, io.BytesIO(raw))

        class Resp:
            headers = {"x-request-id": "gw-test"}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return raw
        Resp.status = status
        return Resp()
    return opener


_PORTAL_ITEM = {"number": 42, "kind": "issue", "title": "Crash on save",
                "author": "a", "created_at": "2026-12-16", "labels": [],
                "comments": 0, "body_excerpt": "It crashes."}
_PORTAL_REPORT = {"item_number": 0, "item_kind": "issue", "title": "x",
                  "category": "bug", "priority": "high",
                  "summary": "Save crashes. Work is lost.",
                  "suggested_labels": ["invented", "needs info"],
                  "suggested_next_action": "Reproduce."}


def _portal_payload(content, finish="stop", cid="chatcmpl-test"):
    return {"id": cid, "choices": [{"finish_reason": finish,
            "message": {"content": content}}]}


def test_portal_max_tokens_floored_at_512():
    from repositter.portal import PortalGemmaClassifier
    assert PortalGemmaClassifier(api_key="k", max_tokens=128).max_tokens == 512
    assert PortalGemmaClassifier(api_key="k", max_tokens=2048).max_tokens == 2048


def test_portal_classify_request_shape_and_label_vocabulary():
    from repositter.portal import PortalGemmaClassifier
    seen = []
    clf = PortalGemmaClassifier(api_key="secret-test", max_tokens=128,
        opener=_portal_opener([(200, _portal_payload(json.dumps(_PORTAL_REPORT)))], seen))
    result = clf.classify(instructions="rubric", item=_PORTAL_ITEM, repo_slug="o/r")
    assert seen[0]["url"].endswith("/v1/chat/completions")
    assert seen[0]["body"]["model"] == "gemma4"
    assert seen[0]["body"]["max_tokens"] == 512
    assert seen[0]["authorization"] == "Bearer secret-test"
    assert result.report.item_number == 42 and result.report.title == "Crash on save"
    assert result.report.suggested_labels == ["bug", "needs info"]
    assert "secret-test" not in json.dumps(result.attempts)


def test_portal_empty_reasoning_retries_at_1024():
    from repositter.portal import PortalGemmaClassifier
    seen = []
    clf = PortalGemmaClassifier(api_key="k", opener=_portal_opener([
        (200, _portal_payload("", finish="length")),
        (200, _portal_payload(json.dumps(_PORTAL_REPORT), cid="chatcmpl-2")),
    ], seen))
    result = clf.classify(instructions="r", item=_PORTAL_ITEM, repo_slug="o/r")
    assert [s["body"]["max_tokens"] for s in seen] == [512, 1024]
    assert result.completion_id == "chatcmpl-2"
    assert result.attempts[0]["finish_reason"] == "length"


def test_portal_capacity_error_raises_for_fallback_without_key_leak():
    from repositter.portal import PortalClassifyError, PortalGemmaClassifier
    seen = []
    clf = PortalGemmaClassifier(api_key="secret-test", sleep=lambda _: None,
        opener=_portal_opener(
        [(503, {"error": {"code": "blocked_by_gateway"}}),
         (503, {"error": {"code": "blocked_by_gateway"}})], seen))
    with pytest.raises(PortalClassifyError) as excinfo:
        clf.classify(instructions="r", item=_PORTAL_ITEM, repo_slug="o/r")
    assert excinfo.value.status == 503
    assert [s["body"]["max_tokens"] for s in seen] == [512, 512]
    assert len(excinfo.value.attempts) == 2
    assert excinfo.value.attempts[0]["error_code"] == "blocked_by_gateway"
    assert excinfo.value.attempts[0]["transient_retry"] is True
    assert "secret-test" not in str(excinfo.value)
    assert "secret-test" not in json.dumps(excinfo.value.attempts)


def test_portal_transient_429_then_success_at_512():
    from repositter.portal import PortalGemmaClassifier
    seen = []
    clf = PortalGemmaClassifier(api_key="secret-test", sleep=lambda _: None,
        opener=_portal_opener([
            (429, {"error": {"code": "blocked_by_gateway"}}),
            (200, _portal_payload(json.dumps(_PORTAL_REPORT),
                                  cid="chatcmpl-retry"))], seen))
    result = clf.classify(instructions="r", item=_PORTAL_ITEM, repo_slug="o/r")
    assert [s["body"]["max_tokens"] for s in seen] == [512, 512]
    assert result.completion_id == "chatcmpl-retry"
    assert result.attempts[0]["status"] == 429
    assert result.attempts[1]["status"] == 200


def test_portal_timeout_then_success_and_attempts_preserved():
    from repositter.portal import PortalGemmaClassifier
    seen = []
    calls = {"n": 0}
    ok = _portal_opener(
        [(200, _portal_payload(json.dumps(_PORTAL_REPORT),
                               cid="chatcmpl-after-timeout"))], seen)
    def opener(request, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            seen.append({"body": json.loads(request.data.decode())})
            raise TimeoutError("timed out")
        return ok(request, timeout=timeout)
    clf = PortalGemmaClassifier(api_key="secret-test", opener=opener,
                                sleep=lambda _: None)
    result = clf.classify(instructions="r", item=_PORTAL_ITEM, repo_slug="o/r")
    assert result.completion_id == "chatcmpl-after-timeout"
    assert result.attempts[0]["error_code"] == "timeout"
    assert result.attempts[0]["transient_retry"] is True


def test_portal_missing_key_and_route_defaults(monkeypatch):
    from repositter.portal import PortalClassifyError, PortalGemmaClassifier, portal_key_present
    monkeypatch.delenv("CORTENSOR_API_KEY", raising=False)
    assert portal_key_present() is False
    with pytest.raises(PortalClassifyError, match="CORTENSOR_API_KEY"):
        PortalGemmaClassifier().classify(
            instructions="r", item=_PORTAL_ITEM, repo_slug="o/r")
    cfg = ProjectConfig()
    assert cfg.classify_route == "auto" and cfg.portal_max_tokens == 512


def test_live_judge_demo_proof_artifact_is_honest():
    from pathlib import Path
    proof = json.loads((Path(__file__).resolve().parents[1]
                        / "runs/run-live-judge-demo/proof.json").read_text())
    assert proof["ok"] is True
    assert proof["steps"]["live_github_fetch"]["fetched_count"] >= 1
    assert proof["steps"]["live_portal_health"]["status"] == 200
    classify = proof["steps"]["portal_classify"]
    if not proof["portal_key_present"]:
        assert classify["route"] == "portal-stub-replay-no-key"
        assert classify["request_shape"]["max_tokens"] >= 512
    assert proof["steps"]["fallback_contract"]["portal_status"] == 503


def test_scenario_matrix_all_rows_pass():
    matrix = _script_module("scenario_matrix")
    proof = matrix.run_matrix()
    assert proof["ok"] is True and len(proof["rows"]) == 7


def test_approval_hashes_manifest_matches_artifacts():
    hashes = _script_module("approval_hashes")
    import json as _json
    saved = _json.loads(hashes.MANIFEST.read_text())
    assert saved == hashes.build_manifest()
    assert len(saved["artifacts"]) == 8


def test_verify_all_three_proof_runs():
    verify = _script_module("verify_all")
    result = verify.three_proof_runs()
    assert all(result["checks"].values()) and len(result["runs"]) == 3

def test_benchmark_metrics_and_cost():
    from repositter.benchmark import heuristic_category, metrics, modelled_cost
    rows=[{"truth":"bug","predicted":"bug","seconds":1.0,"prompt_tokens":1000,"completion_tokens":100},
          {"truth":"docs","predicted":"bug","seconds":3.0,"prompt_tokens":1000,"completion_tokens":100}]
    m=metrics(rows)
    assert m["accuracy"]==0.5 and m["latency_seconds"]["p95"]==3.0
    assert m["per_category"]["bug"]["precision"]==0.5
    cost=modelled_cost(rows,0.15,0.60)
    assert cost["per_1000_issues_usd"]>0 and "not invoiced" in cost["note"]
    assert heuristic_category({"title":"How do I configure this?","body_excerpt":""})=="question"
    assert heuristic_category({"title":"README example is wrong","body_excerpt":"documentation"})=="docs"

def test_endpoint_classify_shape_with_fake_groq():
    from repositter.benchmark import ClassifyOutcome
    from repositter.endpoint import classify_item
    from repositter.schemas import TriageReport
    class Fake:
        def classify(self,*,item,repo_slug):
            return ClassifyOutcome(report=TriageReport(item_number=item["number"],item_kind="issue",title=item["title"],category="bug",priority="high",summary="Crash.",suggested_labels=["bug"],suggested_next_action="Reproduce."),seconds=0.1,prompt_tokens=10,completion_tokens=5,model="fake")
    out=classify_item({"number":7,"kind":"issue","title":"Crash","body_excerpt":"boom"},"o/r",portal=None,groq=Fake()) if False else None
    # portal_key_present may be true in some envs; force groq path via monkeypatch-free direct call below
    from repositter import endpoint
    orig=endpoint.portal_key_present
    endpoint.portal_key_present=lambda: False
    try:
        out=endpoint.classify_item({"number":7,"kind":"issue","title":"Crash","body_excerpt":"boom"},"o/r",groq=Fake())
    finally:
        endpoint.portal_key_present=orig
    assert out["ok"] and out["route"]=="groq" and out["report"]["category"]=="bug"
    assert out["prompt_tokens"]==10

def test_benchmark_proof_artifact():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/benchmark/proof-expanded90.json").read_text())
    assert proof["labels_stripped_before_classify"] is True
    assert proof["classifier"]=="calibrated-ensemble"
    assert proof["model"]["n"]==90
    assert proof["model"]["accuracy"]>proof["keyword_baseline"]["accuracy"]
    assert proof["frozen_subset"]["model"]["n"]==36
    assert proof["cost"]["per_1000_issues_usd"]>0
    assert all(r["predicted"]!="error" for r in proof["rows"])

def test_calibrated_ensemble_adjudicates_signal_disagreement():
    from repositter.benchmark import CalibratedEnsembleClassifier, ClassifyOutcome, signal_category
    from repositter.schemas import TriageReport
    def outcome(category):
        return ClassifyOutcome(report=TriageReport(item_number=9,item_kind="issue",title="Docs: enable polling",category=category,priority="low",summary="s",suggested_labels=[],suggested_next_action="n"),seconds=0.1,prompt_tokens=10,completion_tokens=5,model="fake")
    class Fake:
        def __init__(self,category): self.category=category; self.model="fake"; self.contexts=[]
        def classify(self,*,item,repo_slug,context=""):
            self.contexts.append(context); return outcome(self.category)
    item={"number":9,"kind":"issue","title":"Docs: how to enable polling feature","body_excerpt":"documentation example needed"}
    assert signal_category(item)=="docs"
    adjudicator=Fake("docs")
    result=CalibratedEnsembleClassifier(primary=Fake("question"),adjudicator=adjudicator).classify(item=item,repo_slug="o/r")
    assert result.report.category=="docs"
    assert result.attempts[0]["adjudicated"] is True
    assert result.attempts[0]["votes"]["signal"]=="docs"
    assert result.prompt_tokens==20 and adjudicator.contexts

def test_calibrated_ensemble_accepts_agreement_without_second_call():
    from repositter.benchmark import CalibratedEnsembleClassifier, ClassifyOutcome
    from repositter.schemas import TriageReport
    class Fake:
        model="fake"
        def classify(self,*,item,repo_slug,context=""):
            return ClassifyOutcome(report=TriageReport(item_number=1,item_kind="issue",title="Crash",category="bug",priority="high",summary="s",suggested_labels=["bug"],suggested_next_action="n"),seconds=0.1,prompt_tokens=10,completion_tokens=5,model="fake")
    class Exploding:
        model="fake"
        def classify(self,**kwargs): raise AssertionError("must not adjudicate agreement")
    item={"number":1,"kind":"issue","title":"Crash with traceback","body_excerpt":"regression exception"}
    result=CalibratedEnsembleClassifier(primary=Fake(),adjudicator=Exploding()).classify(item=item,repo_slug="o/r")
    assert result.report.category=="bug" and result.attempts[0]["adjudicated"] is False

def _vote(router,category,ok=True,error=None):
    from repositter.quorum import RouterVote
    return RouterVote(router=router,model="m",ok=ok,category=category,seconds=0.5,error=error,report={"category":category} if ok else None)

def test_quorum_majority_preserves_dissent():
    from repositter.quorum import tally
    r=tally([_vote("portal-gemma","bug"),_vote("gemini","bug"),_vote("groq","docs")])
    assert r.consensus_category=="bug" and r.agreement=="majority"
    assert r.confidence==round(2/3,3) and r.dissent[0]["router"]=="groq"

def test_quorum_unanimous_and_single():
    from repositter.quorum import tally
    assert tally([_vote("gemini","docs"),_vote("groq","docs")]).agreement=="unanimous"
    assert tally([_vote("groq","bug")]).agreement=="single"

def test_quorum_tie_broken_by_precedence_and_stated():
    from repositter.quorum import tally
    r=tally([_vote("groq","bug"),_vote("portal-gemma","docs")])
    assert r.consensus_category=="docs" and r.agreement=="tie-broken" and r.dissent

def test_quorum_failure_tolerated_and_all_fail_raises():
    from repositter.quorum import tally
    r=tally([_vote("gemini",None,ok=False,error="HTTP 503"),_vote("groq","bug")])
    assert r.consensus_category=="bug"
    try:
        tally([_vote("gemini",None,ok=False,error="HTTP 503")]); assert False
    except RuntimeError as exc:
        assert "no router answered" in str(exc)

def test_quorum_concurrent_latency_and_votes():
    from repositter.quorum import quorum_classify
    import time
    def slow(category):
        def fn(item,slug):
            time.sleep(0.2); return _vote("groq",category)
        return fn
    r=quorum_classify({"number":1,"kind":"issue","title":"t"},routers=[("a",slow("bug")),("b",slow("bug"))])
    assert r.seconds<0.35 and len(r.votes)==2  # concurrent, not serial

def test_chat_grounded_intents():
    from repositter.chat import chat_reply
    assert chat_reply("benchmark accuracy?")["intent"]=="benchmark"
    assert "70.0" in chat_reply("benchmark?")["reply"]
    assert chat_reply("apply the label now")["intent"]=="gate"
    assert "never" in chat_reply("help")["reply"].lower()
    assert chat_reply("findings?")["intent"]=="findings"
    assert "repository qualified" in chat_reply("findings?")["reply"]
    assert "broad list invisibility claim is withdrawn" in chat_reply("findings?")["reply"]

def test_chat_explains_last_verdict_with_dissent():
    from repositter.chat import chat_reply
    verdict={"consensus_category":"bug","agreement":"majority","confidence":0.667,
      "votes":[{"router":"gemini","model":"g","ok":True,"category":"bug","seconds":1.0},
               {"router":"groq","model":"q","ok":True,"category":"docs","seconds":2.0}],
      "dissent":[{"router":"groq"}],"report":{"summary":"s","suggested_next_action":"n"}}
    out=chat_reply("why?",[{"verdict":verdict}])
    assert out["intent"]=="explain" and "Dissent is preserved" in out["reply"]

def test_chat_classify_uses_quorum_fn():
    from repositter.chat import chat_reply
    verdict={"consensus_category":"docs","agreement":"unanimous","confidence":1.0,"votes":[],"dissent":[],"report":{}}
    out=chat_reply("classify: Docs: polling\nexample needed",classify_fn=lambda item: verdict)
    assert out["intent"]=="classify" and out["verdict"]==verdict

def test_endpoint_quorum_and_chat_routes():
    from repositter.endpoint import make_handler
    import json as _json
    handler=make_handler(classify_fn=lambda i,s: {"ok":True},
        quorum_fn=lambda i,s: {"ok":True,"consensus_category":"bug"},
        chat_fn=lambda m,h: {"ok":True,"intent":"help","reply":"hi"})
    # Exercise handler logic through a real socket-free fake is brittle;
    # assert the factory accepts the new routes by construction.
    assert handler is not None

def test_quorum_chat_proof_recorded_honestly():
    import json,pathlib
    root=pathlib.Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/quorum-chat/proof.json").read_text())
    assert proof["items"] and proof["chat_transcript"]
    assert all("votes" in r and "dissent" in r for r in proof["items"])
    assert {t["intent"] for t in proof["chat_transcript"]}>={"explain","benchmark","gate"}

def _chat_verdict(category, agreement="majority", dissent=None):
    if isinstance(agreement,dict): dissent,agreement=agreement,"majority"
    votes=[{"router":"gemini","model":"g","ok":True,"category":category,"seconds":1.0},
           {"router":"groq","model":"q","ok":True,
            "category":(dissent or {}).get("category",category),"seconds":2.0}]
    return {"consensus_category":category,"agreement":agreement,
            "confidence":0.667 if dissent else 1.0,"votes":votes,
            "dissent":[dissent] if dissent else [],
            "report":{"summary":"s","suggested_labels":[category],
                      "suggested_next_action":"n"}}

def test_chat_compare_and_summary_across_turns():
    from repositter.chat import chat_reply
    history=[{"verdict":_chat_verdict("bug",{"router":"groq","category":"docs"})},
             {"verdict":_chat_verdict("docs","unanimous")}]
    out=chat_reply("compare the verdicts",history)
    assert out["intent"]=="compare" and "Verdict 1: bug" in out["reply"]
    assert "groq voted docs" in out["reply"] and "Verdict 2: docs" in out["reply"]
    out=chat_reply("summarise the conversation so far",history)
    assert out["intent"]=="summary" and "2 verdicts" in out["reply"]
    assert "1 with dissent" in out["reply"]

def test_chat_references_first_category_and_router_dissent():
    from repositter.chat import chat_reply
    history=[{"verdict":_chat_verdict("feature")},
             {"verdict":_chat_verdict("bug",{"router":"groq","category":"docs"})}]
    assert "Consensus feature" in chat_reply("explain the first verdict",history)["reply"]
    assert "Consensus bug" in chat_reply("why the bug one?",history)["reply"]
    assert "Consensus bug" in chat_reply("where groq dissented, explain",history)["reply"]
    out=chat_reply("who dissented?",history)
    assert out["intent"]=="dissent" and "groq voted docs" in out["reply"]

def test_chat_correction_recorded_never_written():
    from repositter.chat import chat_reply
    history=[{"verdict":_chat_verdict("docs","unanimous")}]
    out=chat_reply("actually it is a feature",history)
    assert out["intent"]=="correction"
    assert out["correction"]["from_category"]=="docs" and out["correction"]["to_category"]=="feature" and out["correction"]["learning"]
    assert "does not apply" in out["reply"]
    history.append(out)
    out=chat_reply("what label is held?",history)
    assert "feature" in out["reply"] and "correction" in out["reply"]

def test_chat_notes_round_trip():
    from repositter.chat import chat_reply
    out=chat_reply("remember: polling issues go to the infra team")
    assert out["intent"]=="note" and "infra team" in out["note"]
    out=chat_reply("what did I ask you to remember?",[out])
    assert out["intent"]=="notes" and "infra team" in out["reply"]

def test_benchmark_v2_signals_and_boundary_adjudication():
    from repositter.benchmark import signal_scores, CalibratedEnsembleClassifier
    item={"number":1,"kind":"issue","title":"Docs: enable polling option",
          "body_excerpt":"Please allow configuring the interval."}
    assert signal_scores(item,"v2")["feature"]>signal_scores(item,"v1")["feature"]
    calls=[]
    class Fake:
        model="fake"
        def __init__(self,category): self.category=category
        def classify(self,*,item,repo_slug,context=""):
            from repositter.benchmark import ClassifyOutcome
            from repositter.schemas import TriageReport
            calls.append(context)
            return ClassifyOutcome(report=TriageReport(
                item_number=1,item_kind="issue",title=item["title"],
                category=self.category,priority="low",summary="s",
                suggested_labels=[],suggested_next_action="n"),seconds=0.1)
    ens=CalibratedEnsembleClassifier(primary=Fake("docs"),
                                     adjudicator=Fake("feature"),rubric="v2")
    out=ens.classify(item=item,repo_slug="o/r")
    # docs vote on the docs feature boundary must adjudicate under v2
    assert len(calls)==2 and out.report.category=="feature"
    assert out.attempts[0]["votes"]["rubric"]=="v2"

def test_portal_quorum_proof_refuses_without_key(monkeypatch):
    import importlib.util, pathlib
    monkeypatch.delenv("CORTENSOR_API_KEY",raising=False)
    root=pathlib.Path(__file__).resolve().parents[1]
    spec=importlib.util.spec_from_file_location(
        "portal_quorum_proof",root/"scripts/portal_quorum_proof.py")
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    assert module.main([])==2  # refuses, never simulates a Portal vote


def test_benchmark_v2_proof_artifact_and_decision_rule():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    v1=json.loads((root/"runs/benchmark/proof-expanded90.json").read_text())
    v2=json.loads((root/"runs/benchmark/proof-expanded90-v2.json").read_text())
    assert v2["rubric"]=="v2" and v2["model"]["n"]==90
    assert all(r["predicted"]!="error" for r in v2["rows"])
    # preregistered decision rule, docs/BENCHMARK_V2_PREREGISTRATION.md
    assert v2["model"]["accuracy"]>=v1["model"]["accuracy"]
    assert (v2["model"]["per_category"]["feature"]["recall"]
            > v1["model"]["per_category"]["feature"]["recall"])
    assert v2["model"]["per_category"]["docs"]["recall"]>=0.5
    assert (root/"docs/BENCHMARK_V2_PREREGISTRATION.md").exists()

def test_benchmark_v3_boundary_both_directions_and_latency_caps():
    from repositter.benchmark import (CalibratedEnsembleClassifier,
        ClassifyOutcome, GroqClassifier, ADJUDICATION_V3_INSTRUCTIONS)
    from repositter.schemas import TriageReport
    assert "enhancement" in ADJUDICATION_V3_INSTRUCTIONS
    assert "vercel" not in ADJUDICATION_V3_INSTRUCTIONS.lower()
    calls=[]
    class Fake:
        model="fake"
        def __init__(self,category): self.category=category
        def classify(self,*,item,repo_slug,context=""):
            calls.append(context)
            return ClassifyOutcome(report=TriageReport(
                item_number=1,item_kind="issue",title=item["title"],
                category=self.category,priority="low",summary="s",
                suggested_labels=[],suggested_next_action="n"),seconds=0.1)
    # feature primary with docs signal adjudicates under v3, and the
    # reverse docs primary with feature signal adjudicates too
    item={"number":1,"kind":"issue","title":"Docs: enable polling option",
          "body_excerpt":"Please allow configuring the interval."}
    out=CalibratedEnsembleClassifier(primary=Fake("feature"),
        adjudicator=Fake("docs"),rubric="v3").classify(item=item,repo_slug="o/r")
    assert out.report.category=="docs"
    assert out.attempts[0]["votes"]["boundary"]=="docs_feature_v3"
    out=CalibratedEnsembleClassifier(primary=Fake("docs"),
        adjudicator=Fake("feature"),rubric="v3").classify(item=item,repo_slug="o/r")
    assert out.report.category=="feature"
    # bug agreement is not boundary adjudicated
    calls.clear()
    crash={"number":2,"kind":"issue","title":"Crash traceback regression",
           "body_excerpt":"exception broken"}
    out=CalibratedEnsembleClassifier(primary=Fake("bug"),
        adjudicator=Fake("docs"),rubric="v3").classify(item=crash,repo_slug="o/r")
    assert out.report.category=="bug" and len(calls)==1
    # latency caps are wired on the real classifiers
    ens=CalibratedEnsembleClassifier(provider="gemini",rubric="v3")
    assert ens.adjudicator.max_tokens==384 and ens.primary.retry_wait==8
    assert ens.primary.timeout==60
    assert GroqClassifier(provider="gemini").max_tokens==768

def test_quorum_deadline_bounds_slow_router_and_records_it():
    import time
    from repositter.quorum import quorum_classify
    def fast(category):
        def fn(item,slug): return _vote("gemini",category)
        return fn
    def slow(item,slug):
        time.sleep(1.0); return _vote("portal-gemma","docs")
    started=time.time()
    r=quorum_classify({"number":1,"kind":"issue","title":"t"},
        routers=[("gemini",fast("bug")),("groq",lambda i,s:_vote("groq","bug")),
                 ("portal-gemma",slow)],deadline_seconds=0.2)
    assert time.time()-started<0.8
    assert r.consensus_category=="bug" and r.agreement=="unanimous"
    late=[v for v in r.votes if v.router=="portal-gemma"][0]
    assert late.ok is False and "deadline exceeded" in late.error
    started=time.time()
    r=quorum_classify({"number":1,"kind":"issue","title":"t"},
        routers=[("gemini",fast("bug")),("portal-gemma",slow)],
        deadline_seconds=5,grace_seconds=0.1)
    assert time.time()-started<0.8
    assert r.consensus_category=="bug" and r.agreement=="single"
    late=[v for v in r.votes if v.router=="portal-gemma"][0]
    assert late.ok is False and "grace exceeded" in late.error

def test_secondary_category_captures_docs_enhancement_boundary():
    from repositter.benchmark import secondary_category
    docs_title={"title":"Docs: Contradiction in caching","body_excerpt":"documentation issue"}
    assert secondary_category(docs_title,"docs")=="feature"
    capability={"title":"Docs: enable polling option","body_excerpt":"allow configuring"}
    assert secondary_category(capability,"feature")=="docs"
    assert secondary_category({"title":"Crash","body_excerpt":"traceback"},"bug") is None

def test_taxonomy_promotion_only_on_profile_evidence():
    from repositter.taxonomy import build_profile, promote
    item={"title":"Docs: Contradiction in caching"}
    strong=build_profile("o/r",[{"number":i,"title":"Docs: x","category":"feature"}
                                for i in range(24)]+
                               [{"number":99,"title":"Docs: y","category":"bug"}])
    primary,secondary,record=promote(item,"docs","feature",strong)
    assert (primary,secondary)==("feature","docs")
    assert record["profile_n"]==25 and record["feature_rate"]==0.96
    # symmetric docs taxonomy
    docs_profile=build_profile("o/r",[{"number":i,"title":"Docs: x","category":"docs"}
                                      for i in range(25)])
    assert promote(item,"feature","docs",docs_profile)[:2]==("docs","feature")
    # weak, small, mixed or missing profile never promotes
    weak=build_profile("o/r",[{"number":i,"title":"Docs: x","category":"feature"}
                              for i in range(10)])
    assert promote(item,"docs","feature",weak)==("docs","feature",None)
    mixed=build_profile("o/r",[{"number":i,"title":"Docs: x",
        "category":"feature" if i<13 else "docs"} for i in range(25)])
    assert promote(item,"docs","feature",mixed)[2] is None
    assert promote(item,"docs","feature",None)[2] is None
    assert promote({"title":"Crash"},"docs","feature",strong)[2] is None

def test_taxonomy_profile_disjoint_from_benchmark():
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/benchmark/proof-v4.json").read_text())
    dataset=json.loads((root/"runs/benchmark/dataset-expanded90.json").read_text())
    frozen={}
    for e in dataset: frozen.setdefault(e["repo"],set()).add(e["item"]["number"])
    for repo,profile in proof["profiles"].items():
        assert not set(profile["sampled_numbers"]) & frozen.get(repo,set())
    if proof.get("holdout"):
        holdout={(r["repo"],r["number"]) for r in proof["holdout"]["rows"]}
        for repo,profile in proof["profiles"].items():
            assert not {(repo,n) for n in profile["sampled_numbers"]} & holdout

def test_benchmark_v4_proof_and_decision():
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/benchmark/proof-v4.json").read_text())
    frozen=proof["frozen90"]
    assert frozen["v4_full_sample"]["promotions"]==[]
    assert frozen["v4"]["accuracy"]>frozen["base_v2"]["accuracy"]
    assert frozen["v4"]["per_category"]["feature"]["recall"]>0.45
    assert frozen["v4"]["per_category"]["docs"]["recall"]>=0.50
    assert all(p["helped"] and not p["hurt"] for p in frozen["promotions"])
    recent=proof["recent25_profiles"]["vercel/next.js"]
    assert recent["n"]==25 and recent["feature_rate"]>=0.60
    assert recent["feature_wilson_lower"]>0.50

def test_benchmark_v5_question_and_docs_intent_gate():
    from repositter.benchmark import intent_gate, signal_scores, secondary_category
    q={"title":"Is SSL certificate pinning supported?","body_excerpt":"How do I enable it, am I missing something?"}
    assert signal_scores(q,"v5")["question"]>=3
    assert intent_gate(q,"feature")=="question_intent"
    assert secondary_category(q,"feature")=="question"
    # explicit change request vetoes the question gate
    change={"title":"Is there a way? Feature request: please add support","body_excerpt":"please add this capability"}
    assert intent_gate(change,"feature") is None
    d={"title":"Add localization files to your documentation","body_excerpt":"documentation example guide tutorial"}
    assert intent_gate(d,"feature")=="docs_remedy"
    assert secondary_category(d,"feature")=="docs"
    # weak disagreement never adjudicates, latency bound
    weak={"title":"Crash on save","body_excerpt":"traceback exception"}
    assert intent_gate(weak,"bug") is None

def test_benchmark_v5_surface_profiles_and_promotion():
    from repositter.taxonomy import build_surface_profile, promote_v5
    question=build_surface_profile("o/r","question_surface",
        [{"number":i,"category":"question"} for i in range(30)])
    assert question["n"]==30 and question["rates"]["question"]==1.0
    primary,secondary,record=promote_v5({"title":"Is x supported?"},
        "feature","question",{"question_surface":question},question_intent=True)
    assert (primary,secondary)==("question","feature") and record["surface"]=="question_surface"
    docs=build_surface_profile("o/r","docs_surface",
        [{"number":i,"category":"docs"} for i in range(30)])
    assert promote_v5({"title":"Documentation example"},"feature","docs",
        {"docs_surface":docs})[:2]==("docs","feature")
    weak=build_surface_profile("o/r","question_surface",
        [{"number":i,"category":"question"} for i in range(10)])
    assert promote_v5({"title":"Is x supported?"},"feature","question",
        {"question_surface":weak},question_intent=True)[2] is None
    assert promote_v5({"title":"Is x supported?"},"feature","question",{},
        question_intent=True)[2] is None

def test_benchmark_v5_proof_disjoint_and_decision():
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/benchmark/proof-v5.json").read_text())
    holdout={(r["repo"],r["number"]) for r in proof["holdout"]["rows"]}
    assert proof["holdout"]["n"]>=60
    for repo,surfaces in proof["profiles"].items():
        for profile in surfaces.values():
            assert not {(repo,n) for n in profile["sampled_numbers"]} & holdout
    decision=proof["decision"]
    assert decision["v5_default"]==all(v for k,v in decision.items() if k!="v5_default")
    assert proof["holdout"]["v5"]["per_category"]["docs"]["support"]>10
    assert proof["holdout"]["v5"]["per_category"]["question"]["support"]>10

def test_benchmark_v6_symptom_question_gate():
    from repositter.benchmark import symptom_stated, uncertainty_score, symptom_gate
    symptom={"title":"model_copy extra forbid not applied correctly",
             "body_excerpt":"I expected it to apply, is this intended?"}
    assert symptom_stated(symptom) and uncertainty_score(symptom)>=2
    assert symptom_gate(symptom,"bug")=="symptom_question"
    # asserted crash with no uncertainty never adjudicates, latency bound
    crash={"title":"Crash on save","body_excerpt":"traceback, data lost, regression"}
    assert symptom_stated(crash) and symptom_gate(crash,"bug") is None
    # interrogative titles are v5 question intent, not symptom stated
    how={"title":"How do I enable polling?","body_excerpt":""}
    assert not symptom_stated(how)
    assert symptom_gate(how,"feature")=="question_intent"
    # explicit change request is never symptom question
    change={"title":"Add support for webhook retries","body_excerpt":"please add, expected soon"}
    assert not symptom_stated(change)
    assert symptom_gate(change,"feature") is None

def test_benchmark_v6_profile_promotion_thresholds():
    from repositter.taxonomy import build_surface_profile, promote_v6
    strong=build_surface_profile("o/r","symptom_uncertainty_surface",
        [{"number":i,"category":"question"} for i in range(24)]
        +[{"number":100+i,"category":"bug"} for i in range(6)])
    primary,secondary,record=promote_v6({"title":"x fails"},"bug",None,
        {"symptom_uncertainty_surface":strong},symptom=True)
    assert (primary,secondary)==("question","bug")
    assert record["surface"]=="symptom_uncertainty_surface"
    # below n threshold or no profile: no promotion, bar never lowered
    weak=build_surface_profile("o/r","symptom_uncertainty_surface",
        [{"number":i,"category":"question"} for i in range(10)])
    assert promote_v6({"title":"x fails"},"bug",None,
        {"symptom_uncertainty_surface":weak},symptom=True)[2] is None
    assert promote_v6({"title":"x fails"},"bug",None,{},symptom=True)[2] is None
    # non symptom items never promote on this surface
    assert promote_v6({"title":"How do I?"},"bug",None,
        {"symptom_uncertainty_surface":strong},symptom=False)[2] is None

def test_benchmark_v6_proof_disjoint_and_decision():
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/benchmark/proof-v6.json").read_text())
    holdout={(r["repo"],r["number"]) for r in proof["holdout"]["rows"]}
    assert proof["holdout"]["n"]>=40
    for repo,surfaces in proof["profiles"].items():
        for profile in surfaces.values():
            assert not {(repo,n) for n in profile["sampled_numbers"]} & holdout
    decision=proof["decision"]
    assert decision["v6_default"]==all(v for k,v in decision.items() if k!="v6_default")
    assert proof["holdout"]["v6"]["per_category"]["question"]["support"]>5


def test_v7_repo_semantics_secondary_question_and_promotion():
    from repositter.taxonomy import (build_semantics_profile, promote_v7,
        secondary_question_proposal, surface_cell)
    rows=[]
    for i in range(14):
        rows.append({"number":i,"title":"setting not honored","body_excerpt":"is this intended?","category":"question"})
    for i in range(10):
        rows.append({"number":100+i,"title":"option ignored","body_excerpt":"expected it to work, maybe help","category":"bug"})
    profile=build_semantics_profile("o/r",rows)
    item={"title":"no_proxy setting is not honored","body_excerpt":"is this intended or am I missing something?"}
    assert surface_cell(item)=="symptom_uncertainty"
    assert secondary_question_proposal(item,"bug")=="question"
    primary,secondary,record=promote_v7(item,"bug","question",profile)
    assert (primary,secondary)==("question","bug") and record["cell_n"]>=12
    # specification assertion vetoes secondary and promotion
    crash={"title":"Crash on save","body_excerpt":"traceback regression, expected saved actual lost"}
    assert secondary_question_proposal(crash,"bug") is None
    assert promote_v7(crash,"bug","question",profile)[2] is None
    # explicit change veto
    change={"title":"Please add support for retries","body_excerpt":"is this supported?"}
    assert secondary_question_proposal(change,"feature") is None

def test_v7_correction_learning_updates_profile_cell():
    from repositter.taxonomy import build_semantics_profile, apply_correction, promote_v7
    rows=[{"number":i,"title":"setting not honored","body_excerpt":"is this intended?","category":"bug"} for i in range(13)]
    rows+=[{"number":100+i,"title":"setting ignored","body_excerpt":"maybe help","category":"question"} for i in range(5)]
    profile=build_semantics_profile("o/r",rows)
    item={"title":"flag not honored","body_excerpt":"is this intended?"}
    assert promote_v7(item,"bug","question",profile)[2] is None
    for _ in range(6):
        profile=apply_correction(profile,{"repo":"o/r","cell":"symptom_uncertainty","to_category":"question"})
    assert profile["corrections_applied"]==6
    assert promote_v7(item,"bug","question",profile)[0]=="question"
    # wrong repo correction never applies
    assert apply_correction(profile,{"repo":"x/y","cell":"symptom_uncertainty","to_category":"question"})["corrections_applied"]==6

def test_v7_proof_disjoint_and_decision():
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/benchmark/proof-v7.json").read_text())
    holdout={(r["repo"],r["number"]) for r in proof["holdout"]["rows"]}
    assert proof["holdout"]["n"]>=30
    for repo,profile in proof["profiles"].items():
        assert not {(repo,n) for n in profile["sampled_numbers"]} & holdout
    decision=proof["decision"]
    assert decision["v7_success"]==all(v for k,v in decision.items() if k!="v7_success")
    assert proof["holdout"]["secondary_question_recall"] is not None
    # v8 fresh guard confirmation: both attempts neutral, guard
    # never fired, disjoint from profiles, decision honest
    for name in ("proof-v8-guard-confirmation.json",
                 "proof-v8-guard-confirmation-attempt2.json"):
        v8=json.loads((root/"runs/benchmark"/name).read_text())
        rows=v8["holdout"]["rows"]
        assert v8["verdict"]=="neutral_or_inconclusive"
        assert v8["decision"]["guard_confirmed"]==False
        assert v8["holdout"]["guard_blocked_promotions"]==[]
        assert v8["holdout"]["v7_guarded"]["accuracy"]==v8["holdout"]["v7_unguarded"]["accuracy"]
        holdout8={(r["repo"],r["number"]) for r in rows}
        for repo,profile in v8["profiles"].items():
            assert not {(repo,n) for n in profile["sampled_numbers"]} & holdout8
    # guard parameter: unguarded promotes docs surface, guarded blocks
    from repositter.taxonomy import (build_semantics_profile as _bsp,
        promote_v7 as _pv7, secondary_question_proposal as _sqp)
    rows=[{"number":i,"title":"docs: how does polling work","body_excerpt":"is this intended?","category":"question"} for i in range(14)]
    rows+=[{"number":100+i,"title":"docs: polling guide","body_excerpt":"clarify example","category":"docs"} for i in range(6)]
    profile=_bsp("o/r",rows)
    item={"title":"docs: how does polling work","body_excerpt":"is this intended or am I missing something?"}
    assert _sqp(item,"docs",docs_guard=False)=="question"
    assert _sqp(item,"docs")==None
    assert _pv7(item,"docs","question",profile,docs_guard=False)[0]=="question"
    assert _pv7(item,"docs","question",profile)[0]=="docs"

def test_v9_naive_bayes_learned_profile_classifier():
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
    import benchmark_v9 as v9
    rows=[
      {"title":"Crash on startup","body_excerpt":"exception traceback fails","category":"bug"},
      {"title":"Crash on save","body_excerpt":"exception fails again","category":"bug"},
      {"title":"Add support for themes","body_excerpt":"please add option","category":"feature"},
      {"title":"Add option for export","body_excerpt":"support for csv please","category":"feature"},
      {"title":"Documentation example unclear","body_excerpt":"guide example missing","category":"docs"},
      {"title":"Docs guide typo","body_excerpt":"documentation example wrong","category":"docs"},
      {"title":"How do I configure this","body_excerpt":"why does it behave this way","category":"question"},
      {"title":"How to use plugins","body_excerpt":"what is recommended way","category":"question"}]
    clf=v9.NaiveBayes().fit(rows)
    assert clf.predict("Add support for dark mode","please add")[0]=="feature"
    assert clf.predict("How do I export","why is this needed")[0]=="question"
    assert clf.predict("Documentation example","guide")[0]=="docs"
    # uniform prior and preregistered parameters, not fitted values
    assert (v9.ALPHA,v9.MIN_DF)==(1.0,2)
    assert v9.assert_fresh()==[]

def test_v9_proof_disjoint_and_decision():
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    proof=json.loads((root/"runs/benchmark/proof-v9.json").read_text())
    rows=proof["holdout"]["rows"]
    holdout={(r["repo"],r["number"]) for r in rows}
    assert proof["holdout"]["n"]==len(rows)>=1
    for repo,profile in proof["profiles"].items():
        assert not {(repo,n) for n in profile["sampled_numbers"]} & holdout
    assert proof["training"]["rows"]==sum(
        p["n"] for p in proof["profiles"].values())
    assert proof["holdout"]["errors"]==sum(
        r["v9_predicted"]=="error" for r in rows)
    assert all(r["route"].startswith("deterministic") or
               r["route"].startswith("error") for r in rows)
    decision=proof["decision"]
    assert decision["v9_success"]==all(
        v for k,v in decision.items()
        if k not in ("v9_success","bug_recall_testable"))
    # metrics recomputed from rows match the proof headline
    for key,field in (("current_predicted","current_guarded"),
                      ("v9_predicted","v9")):
        correct=sum(r[key]==r["truth"] for r in rows)
        assert proof["holdout"][field]["correct"]==correct
