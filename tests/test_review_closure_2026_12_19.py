"""Review closure 2026-12-19: question intent guard, silent no op
write read-back, inline secret removal. Offline, no network."""
import importlib.util
import json
import sqlite3
from pathlib import Path

from repositter import taxonomy, tools, triage
from repositter.schemas import TriageReport
from repositter.triage import ProjectConfig
from repositter.v10_classifier import classify_v10

ROOT = Path(__file__).resolve().parents[1]


def _item(title, body=""):
    return {"number": 1, "title": title, "body_excerpt": body, "labels": []}


def _profile(rows, repo="o/r"):
    return taxonomy.build_semantics_profile(repo, rows)


# --- 1. question intent guard -------------------------------------------

def test_qst_title_marker_is_question_intent():
    rec = classify_v10(_item("[QST] Updating indices creation for split"))
    assert rec["predicted"] == "question"
    legacy = classify_v10(_item("[QST] Updating indices creation for split"),
                           intent_guard=False)
    assert legacy["predicted"] != "question"


def test_route_a_needs_repo_evidence_or_interrogative_title():
    body = "The export produces nothing. Is this intended?"
    # No profile, declarative title: template boilerplate, no promotion.
    assert classify_v10(_item("Export fails silently", body))["predicted"] == "bug"
    # Repo history with a question prior at least 5 percent: promotes.
    profile = _profile([
        {"number": i, "title": "Zebra quokka", "body_excerpt": "",
         "category": "question" if i == 0 else "bug"} for i in range(10)])
    rec = classify_v10(_item("Export fails silently", body), profile)
    assert rec["predicted"] == "question"
    assert rec["promotion"]["route"] == "explicit_uncertainty_bug_surface"


def test_route_c_repo_question_prior_promotes_with_vetoes_intact():
    # Question history sits in a different surface cell, so only the
    # repo prior route can fire for this item.
    profile = _profile([
        {"number": i,
         "title": "How do I poll?" if i < 2 else "Zebra quokka",
         "body_excerpt": "",
         "category": "question" if i < 2 else "bug"} for i in range(10)])
    rec = classify_v10(_item("Overlapping LTS releases",
                              "not sure which one to use, please help"),
                       profile)
    assert rec["predicted"] == "question"
    assert rec["promotion"]["route"] == "repo_question_prior"
    assert rec["promotion"]["repo_question_prior"] == 0.2
    # Explicit change request still vetoes, prior or not.
    vetoed = classify_v10(_item("Please add support for LTS pinning",
                                 "feature request, not sure, please help"),
                          profile)
    assert vetoed["promotion"] is None
    # Below 10 percent prior: no route C.
    weak = _profile([
        {"number": i,
         "title": "How do I poll?" if i == 0 else "Zebra quokka",
         "body_excerpt": "",
         "category": "question" if i == 0 else "bug"} for i in range(20)])
    assert classify_v10(_item("Overlapping LTS releases",
                               "not sure which one to use, please help"),
                        weak)["promotion"] is None


def test_promote_v7_prior_branch_cannot_override_cell_plurality():
    # v7 ruff shape: docs majority cell, high repo question prior.
    rows = ([{"number": i, "title": "Document the option",
              "body_excerpt": "", "category": "docs"} for i in range(10)]
            + [{"number": 100 + i, "title": "Document the option",
                "body_excerpt": "", "category": "question"}
               for i in range(5)]
            + [{"number": 200 + i, "title": "How do I poll?",
                "body_excerpt": "", "category": "question"}
               for i in range(30)])
    profile = _profile(rows)
    item = {"title": "Document argfile support",
            "body_excerpt": "not sure, please help"}
    primary, _secondary, record = taxonomy.promote_v7(
        item, "docs", "question", profile, docs_guard=False)
    assert record is None and primary == "docs"


# --- 2. silent no op guard ----------------------------------------------

def _report(number=805, category="bug"):
    return TriageReport(item_number=number, item_kind="issue", title="x",
                        category=category, priority="high", summary="s",
                        suggested_labels=["bug"],
                        suggested_next_action="n")


def _memory_db(tmp_path, rows):
    db_dir = tmp_path / ".openminion" / "memory"
    db_dir.mkdir(parents=True)
    con = sqlite3.connect(db_dir / "memory.db")
    con.execute("CREATE TABLE memory_records (key TEXT, content_json TEXT)")
    con.executemany("INSERT INTO memory_records VALUES (?, ?)", rows)
    con.commit()
    con.close()
    return tmp_path


class _Result:
    run_id = "run-x"
    text = "done"
    run_state = "completed"
    session_id = "s"
    thread_id = "thread-held"
    metadata = {}
    stats = {}


def test_record_stale_wrong_category_cannot_mask_silent_refusal(
        tmp_path, monkeypatch):
    project = _memory_db(tmp_path, [(
        "fact:triaged_openminion_openminion_805",
        json.dumps("Triaged openminion/openminion issue #805 'old': "
                   "category=docs priority=low labels=documentation "
                   "on 2026-11-01"))])

    class RefusingAgent:
        def __init__(self, **kwargs):
            pass

        def run(self, prompt, timeout_seconds=None):
            return _Result()  # claims done, writes nothing

    monkeypatch.setattr(triage, "Agent", RefusingAgent)
    out = triage._record_reports(ProjectConfig(), object(), project,
                                 tmp_path / "run", [_report()], "sess")
    assert out["ok"] is False
    assert out["missing_from_store"] == [805]
    assert out["verified_in_store"] == []
    assert "did not write" in out["error"]


def test_record_stale_correct_category_is_idempotent(tmp_path, monkeypatch):
    project = _memory_db(tmp_path, [(
        "fact:triaged_openminion_openminion_805",
        json.dumps("Triaged openminion/openminion issue #805 'x': "
                   "category=bug priority=high labels=bug on 2026-12-18"))])

    class RefusingAgent:
        def __init__(self, **kwargs):
            pass

        def run(self, prompt, timeout_seconds=None):
            return _Result()

    monkeypatch.setattr(triage, "Agent", RefusingAgent)
    out = triage._record_reports(ProjectConfig(), object(), project,
                                 tmp_path / "run", [_report()], "sess")
    assert out["ok"] is True and out["verified_in_store"] == [805]


def test_record_no_reports_and_unreadable_store_fail_loudly(
        tmp_path, monkeypatch):
    out = triage._record_reports(ProjectConfig(), object(), tmp_path,
                                 tmp_path / "run", [], "sess")
    assert out["ok"] is False and "no reports" in out["error"]
    project = _memory_db(tmp_path / "p", [])
    (project / ".openminion" / "memory" / "memory.db").write_bytes(b"junk")
    out = triage._record_reports(ProjectConfig(), object(), project,
                                 tmp_path / "run", [_report()], "sess")
    assert out["ok"] is False and "could not read memory store" in out["error"]


def _held_agent(resumed_text="applied"):
    class FakeAgent:
        def __init__(self, **kwargs):
            pass

        def run(self, prompt, timeout_seconds=None, thread_id=None):
            result = _Result()
            if prompt == "yes":
                result.text = resumed_text
                result.metadata = {"respond_kind": "assistant"}
            else:
                result.metadata = {
                    "respond_kind": "policy_confirmation_prompt"}
            return result

    return FakeAgent


def test_approved_write_silent_no_op_fails_loudly(tmp_path, monkeypatch):
    monkeypatch.setattr(triage, "Agent", _held_agent())
    out = triage._propose_write(
        ProjectConfig(), object(), tmp_path / "run", [_report()], "sess",
        approve_write=True,
        verify_issue=lambda o, r, n: {"labels": []})
    assert out["approved"] is True and out["label_landed"] is False
    assert out["ok"] is False and "did not land" in out["error"]


def test_approved_write_readback_failure_fails_loudly(tmp_path, monkeypatch):
    monkeypatch.setattr(triage, "Agent", _held_agent())

    def broken(o, r, n):
        raise RuntimeError("gateway down")

    out = triage._propose_write(
        ProjectConfig(), object(), tmp_path / "run", [_report()], "sess",
        approve_write=True, verify_issue=broken)
    assert out["ok"] is False and out["label_landed"] is False
    assert "read-back failed" in out["error"]


def test_write_tool_verifies_returned_labels_and_comment(monkeypatch):
    tools.configure("owner", "repo")
    monkeypatch.setattr(tools.github_api, "add_labels",
                        lambda o, r, n, labels: [])
    out = tools.propose_github_write(42, "add_label", label="bug")
    assert out.startswith("error") and "not verified" in out
    monkeypatch.setattr(tools.github_api, "add_labels",
                        lambda o, r, n, labels: [{"name": "bug"}])
    assert tools.propose_github_write(42, "add_label", label="bug") == \
        "applied label 'bug' to owner/repo#42"
    monkeypatch.setattr(tools.github_api, "add_comment",
                        lambda o, r, n, body: {})
    out = tools.propose_github_write(42, "post_comment", comment="hi")
    assert out.startswith("error") and "not verified" in out


# --- 3. inline secret removal -------------------------------------------

def _judge_setup():
    spec = importlib.util.spec_from_file_location(
        "judge_setup", ROOT / "scripts" / "judge_setup.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _assert_no_inline_secret(config):
    for name, values in config.get("providers", {}).items():
        assert "api_key" not in values, name
        assert values.get("api_key_env"), name


def test_example_config_has_no_inline_secret():
    template = json.loads((ROOT / "config" / "agents.example.json").read_text())
    _assert_no_inline_secret(template)
    assert "local-relay-placeholder" not in json.dumps(template)


def test_generated_config_strips_inherited_inline_secret():
    setup = _judge_setup()
    template = json.loads((ROOT / "config" / "agents.example.json").read_text())
    existing = {"providers": {
        "groq": {"api_key": "local-relay-placeholder", "keep": 1},
        "other": {"api_key": "whatever", "api_key_env": "OTHER_API_KEY"}}}
    merged = setup.merge_config(existing, template, "groq")
    for values in merged["providers"].values():
        assert "api_key" not in values
    _assert_no_inline_secret(
        {"providers": {k: v for k, v in merged["providers"].items()
                       if k in template["providers"]}})
    assert merged["providers"]["groq"]["keep"] == 1
