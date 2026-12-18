"""Real write proof guards with a fake transport. No network, no real
GitHub write, no credential value anywhere: the token used below is a
literal fake and is asserted absent from every recorded artifact."""

import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest

from repositter import github_api, tools, triage
from repositter.schemas import TriageReport
from repositter.triage import ProjectConfig

ROOT = Path(__file__).resolve().parents[1]


def _script_module():
    spec = importlib.util.spec_from_file_location(
        "real_write_proof", ROOT / "scripts" / "real_write_proof.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeGitHub:
    """In memory GitHub transport behind github_api._request's shape."""

    def __init__(self, login="Godson-droid", permissions=None, labels=(),
                 state="open", user_status=200, write_status=200):
        self.login = login
        self.permissions = permissions or {"push": True, "pull": True}
        self.labels = list(labels)
        self.state = state
        self.user_status = user_status
        self.write_status = write_status
        self.calls = []

    def request(self, method, path, body=None, auth=True, fallback_unauth=True):
        self.calls.append((method, path, body))
        if method == "GET" and path == "/user":
            if self.user_status != 200:
                return self.user_status, {"message": "Bad credentials"}
            return 200, {"login": self.login, "id": 1}
        if method == "GET" and path == "/repos/Godson-droid/repositter-scratch":
            return 200, {"permissions": self.permissions}
        if method == "GET" and path.endswith("/issues/1"):
            return 200, {"state": self.state, "title": "scratch",
                         "labels": [{"name": n} for n in self.labels],
                         "html_url": "https://example.invalid/issues/1"}
        if method == "POST" and path.endswith("/issues/1/labels"):
            if self.write_status not in (200, 201):
                return self.write_status, {"message": "Bad credentials"}
            self.labels.extend(body["labels"])
            return 200, [{"name": n} for n in self.labels]
        return 404, {"message": f"unrouted {method} {path}"}


def _wire(monkeypatch, fake):
    monkeypatch.setattr(github_api, "_request", fake.request)


# --- preflight: auth before model, failure captured -------------------------

def test_preflight_passes_for_own_repo_with_push(monkeypatch):
    fake = FakeGitHub()
    _wire(monkeypatch, fake)
    mod = _script_module()
    record = mod.run_preflight(github_api, "Godson-droid", "repositter-scratch", 1, "bug")
    assert record["ok"] is True
    assert record["auth"]["login"] == "Godson-droid"
    assert record["auth"]["can_write"] is True
    assert [c[0] for c in fake.calls] == ["GET", "GET", "GET"]  # reads only


def test_preflight_captures_401_instead_of_masking_it(monkeypatch):
    fake = FakeGitHub(user_status=401)
    _wire(monkeypatch, fake)
    mod = _script_module()
    record = mod.run_preflight(github_api, "Godson-droid", "repositter-scratch", 1, "bug")
    assert record["ok"] is False
    assert record["stage"] == "auth"
    assert record["error"]["http_status"] == 401
    assert "Bad credentials" in record["error"]["message"]
    assert len(fake.calls) == 1  # aborted at whoami, nothing else touched


def test_preflight_refuses_other_accounts_token_and_readonly(monkeypatch):
    mod = _script_module()
    _wire(monkeypatch, FakeGitHub(login="someone-else"))
    record = mod.run_preflight(github_api, "Godson-droid", "repositter-scratch", 1, "bug")
    assert record["ok"] is False and "not repo owner" in record["error"]["message"]

    _wire(monkeypatch, FakeGitHub(permissions={"pull": True}))
    record = mod.run_preflight(github_api, "Godson-droid", "repositter-scratch", 1, "bug")
    assert record["ok"] is False and "no push permission" in record["error"]["message"]


def test_preflight_refuses_label_already_present_and_closed_issue(monkeypatch):
    mod = _script_module()
    _wire(monkeypatch, FakeGitHub(labels=["bug"]))
    record = mod.run_preflight(github_api, "Godson-droid", "repositter-scratch", 1, "bug")
    assert record["ok"] is False and record["stage"] == "label_absent"

    _wire(monkeypatch, FakeGitHub(state="closed"))
    record = mod.run_preflight(github_api, "Godson-droid", "repositter-scratch", 1, "bug")
    assert record["ok"] is False and record["stage"] == "issue_state"


def test_whoami_never_falls_back_to_unauthenticated(monkeypatch):
    seen = []

    def fake_request(method, path, body=None, auth=True, fallback_unauth=True):
        seen.append(fallback_unauth)
        return 401, {"message": "Bad credentials"}

    monkeypatch.setattr(github_api, "_request", fake_request)
    with pytest.raises(github_api.GitHubAPIError) as caught:
        github_api.whoami()
    assert caught.value.status == 401
    assert seen == [False]  # exactly one attempt, fallback disabled


def test_request_401_fallback_only_for_plain_reads(monkeypatch):
    attempts = []

    class FakeOpener:
        def open(self, request, timeout=None):
            attempts.append(request.headers.get("Authorization"))
            raise urllib.error.HTTPError(
                request.full_url, 401, "Unauthorized", {},
                io.BytesIO(json.dumps({"message": "Bad credentials"}).encode()))

    monkeypatch.setattr(github_api, "_OPENER", FakeOpener())
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-for-test")
    # Plain read: authenticated attempt, then one unauthenticated retry.
    status, _ = github_api._request("GET", "/repos/o/r")
    assert status == 401 and len(attempts) == 2 and attempts[1] is None
    # Preflight read and write: no fallback, single attempt each.
    attempts.clear()
    github_api._request("GET", "/user", fallback_unauth=False)
    assert len(attempts) == 1
    attempts.clear()
    github_api._request("POST", "/repos/o/r/issues/1/labels", {"labels": ["bug"]})
    assert len(attempts) == 1


def test_env_token_wins_over_surrogate_and_is_never_recorded(monkeypatch):
    surrogate_calls = []
    monkeypatch.setattr(github_api, "add_surrogate_to_request",
                        lambda *a, **k: surrogate_calls.append(a))
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-for-test")
    assert github_api.credential_source().startswith("GITHUB_TOKEN")

    seen = {}

    class FakeResponse:
        status = 200
        def read(self):
            return json.dumps({"login": "Godson-droid", "id": 1}).encode()
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            return False

    class FakeOpener:
        def open(self, request, timeout=None):
            seen["authorization"] = request.headers.get("Authorization")
            return FakeResponse()

    monkeypatch.setattr(github_api, "_OPENER", FakeOpener())
    assert github_api.whoami()["login"] == "Godson-droid"
    assert seen["authorization"] == "Bearer fake-token-for-test"
    assert surrogate_calls == []  # stale surrogate cannot shadow the own token


# --- sentinel: exact tuple, one attempt, error captured ----------------------

def _sentinel_over(fake):
    mod = _script_module()

    def real_add_labels(owner, repo, number, labels):
        status, payload = sentinel.guarded_request(
            "POST", f"/repos/{owner}/{repo}/issues/{number}/labels",
            {"labels": list(labels)})
        if status not in (200, 201):
            raise github_api.GitHubAPIError("add_labels", status, payload)
        return payload

    sentinel = mod.WriteSentinel("Godson-droid", "repositter-scratch", 1, "bug",
                                 real_add_labels, fake.request)
    return sentinel


def test_sentinel_allows_exact_tuple_once_and_records_outcome():
    fake = FakeGitHub()
    sentinel = _sentinel_over(fake)
    sentinel.guarded_add_labels("Godson-droid", "repositter-scratch", 1, ["bug"])
    assert fake.labels == ["bug"]
    assert sentinel.write_calls[0]["outcome"] == "ok"
    assert sentinel.request_log == [{
        "method": "POST",
        "path": "/repos/Godson-droid/repositter-scratch/issues/1/labels",
        "http_status": 200,
    }]
    with pytest.raises(AssertionError):
        sentinel.guarded_add_labels("Godson-droid", "repositter-scratch", 1, ["bug"])
    assert sentinel.blocked_calls == ["second add_labels"]
    assert fake.labels == ["bug"]  # still exactly one write


def test_sentinel_captures_write_401_with_status_and_payload():
    fake = FakeGitHub(write_status=401)
    sentinel = _sentinel_over(fake)
    with pytest.raises(github_api.GitHubAPIError):
        sentinel.guarded_add_labels("Godson-droid", "repositter-scratch", 1, ["bug"])
    assert fake.labels == []
    assert sentinel.write_calls[0]["outcome"] == "error"
    assert sentinel.write_error["http_status"] == 401
    assert sentinel.write_error["payload"]["message"] == "Bad credentials"
    assert sentinel.request_log[0]["http_status"] == 401
    assert sentinel.request_log[0]["error_payload"]["message"] == "Bad credentials"


def test_sentinel_blocks_every_other_write_route():
    fake = FakeGitHub()
    sentinel = _sentinel_over(fake)
    with pytest.raises(AssertionError):
        sentinel.guarded_add_labels("Godson-droid", "repositter-scratch", 2, ["bug"])
    with pytest.raises(AssertionError):
        sentinel.guarded_add_labels("openminion", "openminion", 805, ["bug"])
    with pytest.raises(AssertionError):
        sentinel.guarded_request("POST", "/repos/Godson-droid/repositter-scratch/issues",
                                 {"title": "x"})
    with pytest.raises(AssertionError):
        sentinel.blocked("add_comment")("Godson-droid", "repositter-scratch", 1, "hi")
    # GETs still pass for readback.
    status, _ = sentinel.guarded_request(
        "GET", "/repos/Godson-droid/repositter-scratch/issues/1")
    assert status == 200
    assert [c for c in fake.calls if c[0] != "GET"] == []


def test_sentinel_install_and_restore_round_trip(monkeypatch):
    fake = FakeGitHub()
    _wire(monkeypatch, fake)
    sentinel = _sentinel_over(fake)
    originals = sentinel.install(github_api)
    try:
        with pytest.raises(AssertionError):
            github_api.create_issue("Godson-droid", "repositter-scratch", "t", "b")
    finally:
        sentinel.restore(github_api, originals)
    assert github_api._request.__self__ is fake  # restored to the fake transport
    assert github_api.create_issue is originals["create_issue"]


# --- tool error surface and second policy prompt ------------------------------

def test_write_tool_returns_structured_error_instead_of_raising(monkeypatch):
    def failing(owner, repo, number, labels):
        raise github_api.GitHubAPIError("add_labels", 401, {"message": "Bad credentials"})

    monkeypatch.setattr(tools.github_api, "add_labels", failing)
    tools.configure("Godson-droid", "repositter-scratch")
    out = tools.propose_github_write(1, "add_label", label="bug")
    assert out.startswith("error: add_label failed http_status=401")
    assert "Bad credentials" in out


def _report():
    return TriageReport(
        item_number=1, item_kind="issue", title="t", category="other",
        priority="low", summary="s", suggested_labels=["bug"],
        suggested_next_action="hold")


def test_second_policy_prompt_recorded_and_never_answered(tmp_path, monkeypatch):
    prompts = []

    class FakeResult:
        def __init__(self, held):
            self.run_id = "held" if held else "resumed"
            self.text = ("openminion: Policy confirmation required.\npropose_github_write"
                         if not held else "held")
            self.run_state = "completed"
            self.session_id = "s"
            self.thread_id = "thread-held"
            self.metadata = {"respond_kind": "policy_confirmation_prompt",
                             "tool_calls_count": "0" if held else "1"}
            self.stats = {} if held else {"tool_errors": 1}

    class FakeAgent:
        def __init__(self, **kwargs):
            pass

        def run(self, prompt, timeout_seconds=None, thread_id=None):
            prompts.append(prompt)
            return FakeResult(held=prompt != "yes")

    monkeypatch.setattr(triage, "Agent", FakeAgent)
    out = triage._propose_write(
        ProjectConfig(owner="Godson-droid", repo="repositter-scratch"),
        object(), tmp_path / "run", [_report()], "sess",
        approve_write=True,
        verify_issue=lambda o, r, n: {"labels": []},
    )
    assert prompts.count("yes") == 1  # one approval, one resume, no re-answer
    assert out["second_policy_prompt"] is True
    assert out["resumed_tool_errors"] == 1
    assert out["label_landed"] is False
    assert out["ok"] is False
    assert "second prompt was not answered" in out["error"]


def test_plan_names_preflight_and_credential_route_without_value(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token-for-test")
    mod = _script_module()
    plan = mod.plan(1, "bug")
    assert plan["network_touched"] is False
    assert plan["credential_source"].startswith("GITHUB_TOKEN")
    assert "fake-token-for-test" not in json.dumps(plan)
    assert any("GET /user" in step for step in plan["preflight_before_model"])
    # Judge route: another operator's own repo shapes the exact strings.
    assert mod.confirm_string(3, "question", "judge", "scratch") == (
        "APPROVE judge/scratch#3 label question")


# --- closed loop: correction, profile, secondary, approval, readback, hash --

def _loop_input():
    return {
        "primary_category": "feature",
        "correction": {"to_category": "bug",
                       "source": "maintainer correction on approval"},
        "history": [
            {"number": 100 + i, "title": f"How does feature {i} work?",
             "body_excerpt": "not sure what is expected", "category": "question"}
            for i in range(20)
        ],
        "history_source": "closed labelled issues, target excluded (fake transport test)",
    }


def _loop_item():
    return {"title": "How does export fail?",
            "body_excerpt": "It does not work and I am not sure this is intended."}


def test_closed_loop_chain_ends_at_approved_label_with_verifier_hash():
    mod = _script_module()
    chain = mod.build_closed_loop(_loop_input(), "Godson-droid",
                                  "repositter-scratch", 1, "question", _loop_item())
    assert [s["stage"] for s in chain["stages"]] == [
        "correction_learning", "profile_update", "secondary_proposal",
        "profile_promotion", "approval"]
    correction, profile, secondary, promotion, approval = chain["stages"]
    assert correction["from_category"] == "feature"
    assert correction["to_category"] == "bug"
    assert profile["corrections_applied"] == 1
    assert profile["profile_n_after"] == profile["profile_n_before"] + 1
    assert secondary["secondary_category"] == "question"  # held, not primary
    assert promotion["final_label"] == "question"  # profile promotion fires
    assert approval["confirm_string"] == (
        "APPROVE Godson-droid/repositter-scratch#1 label question")

    final = mod.finalise_closed_loop(
        chain, ["question"], "question",
        [{"outcome": "ok", "labels": ["question"]}])
    assert final["closed"] is True
    assert final["stages"][-1]["stage"] == "readback"
    assert len(final["verifier_hash"]) == 64
    assert mod.verify_closed_loop(final) is True
    # Tampering with any earlier stage breaks the verifier hash.
    tampered = json.loads(json.dumps(final))
    tampered["stages"][0]["to_category"] = "docs"
    assert mod.verify_closed_loop(tampered) is False
    # A readback without the label never closes the loop.
    unlanded = mod.finalise_closed_loop(chain, [], "question",
                                        [{"outcome": "error"}])
    assert unlanded["closed"] is False


def test_closed_loop_refuses_disjointness_and_label_mismatch():
    mod = _script_module()
    bad = _loop_input()
    bad["history"][0]["number"] = 1  # target inside its own history
    with pytest.raises(ValueError, match="disjoint"):
        mod.build_closed_loop(bad, "Godson-droid", "repositter-scratch",
                              1, "question", _loop_item())
    with pytest.raises(ValueError, match="not the approved label"):
        mod.build_closed_loop(_loop_input(), "Godson-droid",
                              "repositter-scratch", 1, "bug", _loop_item())
    empty = _loop_input(); empty["history"] = []
    with pytest.raises(ValueError, match="non empty"):
        mod.build_closed_loop(empty, "Godson-droid", "repositter-scratch",
                              1, "question", _loop_item())


def test_build_loop_history_from_closed_labelled_issues_reads_only():
    mod = _script_module()

    class FakeAPI:
        @staticmethod
        def list_closed_items(owner, repo):
            return [
                {"number": 1, "title": "target", "body_excerpt": "",
                 "labels": ["bug"]},
                {"number": 7, "title": "How does x work?", "body_excerpt": "unsure",
                 "labels": ["question"]},
                {"number": 8, "title": "unlabelled", "body_excerpt": "",
                 "labels": []},
                {"number": 9, "title": "Docs: guide", "body_excerpt": "",
                 "labels": ["documentation"]},
            ]

    loop_input = mod.build_loop_history(FakeAPI, "Godson-droid",
                                        "repositter-scratch", 1, "feature", "bug")
    assert [row["number"] for row in loop_input["history"]] == [7, 9]
    assert [row["category"] for row in loop_input["history"]] == ["question", "docs"]
    assert "target excluded" in loop_input["history_source"]
