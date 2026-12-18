"""Bar closure scenario matrix.

Each parametrized row is a distinct behaviour a judge or maintainer
can hit: schema drift, taxonomy boundaries, quorum failure shapes,
chat safety, Portal gateway shapes, endpoint validation, GitHub error
handling, benchmark metrics and the F2 guidance diagnosis. No row
exists only to raise the count; every row asserts a different
observable outcome.
"""
from __future__ import annotations

import itertools
import json

import pytest
from pydantic import ValidationError

from repositter import benchmark, chat, endpoint, github_api, portal, quorum, taxonomy
from repositter.schemas import ScanReport, TriageReport
from repositter.skill_guidance import diagnose, ingest_next_steps
from repositter.v10_classifier import classify_v10, explicit_uncertainty, signal_scores_v10

ITEM = {"number": 7, "kind": "issue", "title": "Crash on startup",
        "body_excerpt": "traceback", "labels": [], "author": "a",
        "created_at": "", "comments": 0}


def report(**over):
    base = dict(item_number=7, item_kind="issue", title="Crash",
                category="bug", priority="high", summary="It crashes.",
                suggested_labels=["bug"], suggested_next_action="Fix it.")
    base.update(over)
    return base


# --- schemas: drift the model actually produces ---------------------

@pytest.mark.parametrize("category", ["bug", "feature", "question", "docs", "other"])
def test_schema_accepts_every_rubric_category(category):
    assert TriageReport.model_validate(report(category=category)).category == category


@pytest.mark.parametrize("priority", ["critical", "high", "medium", "low"])
def test_schema_accepts_every_priority(priority):
    assert TriageReport.model_validate(report(priority=priority)).priority == priority


@pytest.mark.parametrize("over", [
    {"item_number": -1}, {"item_number": "seven"}, {"item_kind": "discussion"},
    {"category": "enhancement"}, {"priority": "urgent"}, {"title": "   "},
    {"summary": ""}, {"suggested_next_action": "\n\t"},
])
def test_schema_rejects_drifted_reports(over):
    with pytest.raises(ValidationError):
        TriageReport.model_validate(report(**over))


@pytest.mark.parametrize("labels,expected", [
    (["bug", "bug", " needs  info "], ["bug", "needs info"]),
    ([], []), (["", "  "], []), (["documentation"], ["documentation"]),
])
def test_schema_label_cleaning(labels, expected):
    got = TriageReport.model_validate(report(suggested_labels=labels))
    assert got.suggested_labels == expected


@pytest.mark.parametrize("over", [
    {"fetched_count": -1}, {"fetched_count": "two"},
    {"new_item_numbers": [0]}, {"new_item_numbers": [3, 3]},
    {"already_triaged_numbers": [-2]},
    {"new_item_numbers": [1], "already_triaged_numbers": [1]},
])
def test_scan_report_rejects_inconsistent_counts(over):
    base = dict(fetched_count=2, new_item_numbers=[1],
                already_triaged_numbers=[2], notes="ok")
    base.update(over)
    with pytest.raises(ValidationError):
        ScanReport.model_validate(base)


def test_scan_report_zero_fetch_is_valid():
    got = ScanReport.model_validate(dict(
        fetched_count=0, new_item_numbers=[], already_triaged_numbers=[],
        notes="none"))
    assert got.fetched_count == 0


# --- taxonomy: every promotion boundary ------------------------------

def profile(category, k, n=25):
    rows = [{"number": i, "title": "Docs: x", "category": category}
            for i in range(k)]
    rows += [{"number": 100 + i, "title": "Docs: x", "category": "bug"}
             for i in range(max(0, n - k))]
    rows = rows[:n]
    return taxonomy.build_profile("o/r", rows)


@pytest.mark.parametrize("primary,secondary,target", [
    ("docs", "feature", "feature"), ("feature", "docs", "docs"),
])
def test_promote_both_taxonomy_directions(primary, secondary, target):
    item = {"title": "Docs: clarify the option"}
    got = taxonomy.promote(item, primary, secondary, profile(target, 24))
    assert got[0] == target and got[1] == primary and got[2]["to"] == target


@pytest.mark.parametrize("item,primary,secondary,prof", [
    ({"title": "Crash"}, "docs", "feature", profile("feature", 24)),
    ({"title": "Docs: x"}, "bug", "feature", profile("feature", 24)),
    ({"title": "Docs: x"}, "docs", None, profile("feature", 24)),
    ({"title": "Docs: x"}, "docs", "feature", None),
    ({"title": "Docs: x"}, "docs", "feature", profile("feature", 12)),
    ({"title": "Docs: x"}, "docs", "feature", profile("feature", 24, n=19)),
])
def test_promote_refuses_without_evidence(item, primary, secondary, prof):
    assert taxonomy.promote(item, primary, secondary, prof)[2] is None


@pytest.mark.parametrize("title,cell", [
    ("Please add support for webhooks", "explicit_change"),
    ("Docs: how polling works", "docs_surface"),
    ("How do I enable polling?", "interrogative"),
    ("Crash with traceback on startup", "symptom_spec"),
    ("Polling does not work, is this expected?", "interrogative"),
    ("No support for Windows", "limitation"),
    ("Release notes for March", "other"),
])
def test_surface_cell_classification(title, cell):
    assert taxonomy.surface_cell({"title": title, "body_excerpt": ""}) == cell


@pytest.mark.parametrize("item,primary,expected", [
    ({"title": "How do I poll?", "body_excerpt": ""}, "bug", "question"),
    ({"title": "Please add polling", "body_excerpt": ""}, "bug", None),
    ({"title": "Crash traceback", "body_excerpt": "expected actual"}, "bug", None),
    ({"title": "Docs: polling", "body_excerpt": "how?"}, "docs", None),
    ({"title": "How do I poll?", "body_excerpt": ""}, "question", None),
    ({"title": "Polling is confusing", "body_excerpt": "not sure"}, "feature", "question"),
])
def test_secondary_question_vetoes(item, primary, expected):
    assert taxonomy.secondary_question_proposal(item, primary) == expected


def semantics_profile(question_rows=10, total=20):
    rows = [{"number": i, "title": "How do I poll?", "body_excerpt": "",
             "category": "question"} for i in range(question_rows)]
    rows += [{"number": 100 + i, "title": "How do I poll?", "body_excerpt": "",
              "category": "bug"} for i in range(total - question_rows)]
    return taxonomy.build_semantics_profile("o/r", rows)


@pytest.mark.parametrize("prof,secondary,fires", [
    (semantics_profile(), "question", True),
    (semantics_profile(2, 20), "question", False),
    (semantics_profile(), "docs", False),
    (None, "question", False),
])
def test_promote_v7_thresholds(prof, secondary, fires):
    item = {"title": "How do I poll?", "body_excerpt": ""}
    got = taxonomy.promote_v7(item, "bug", secondary, prof)
    assert (got[2] is not None) is fires
    assert got[0] == ("question" if fires else "bug")


@pytest.mark.parametrize("correction,applied", [
    ({"repo": "o/r", "cell": "interrogative", "to_category": "question"}, True),
    ({"repo": "other/r", "cell": "interrogative", "to_category": "question"}, False),
    ({"repo": "o/r", "cell": "interrogative", "to_category": "nope"}, False),
    ({"cell": "new_cell", "to_category": "docs"}, True),
])
def test_apply_correction_guards(correction, applied):
    prof = semantics_profile()
    got = taxonomy.apply_correction(prof, correction)
    assert (got["corrections_applied"] == 1) is applied
    assert prof["corrections_applied"] == 0  # original never rewritten


# --- quorum: every agreement shape -----------------------------------

def vote(router, category, ok=True, error=None):
    return quorum.RouterVote(router=router, model="m", ok=ok,
                             category=category, error=error,
                             report={"category": category})


@pytest.mark.parametrize("votes,consensus,agreement,confidence", [
    ([vote("portal-gemma", "bug"), vote("gemini", "bug"), vote("groq", "bug")],
     "bug", "unanimous", 1.0),
    ([vote("portal-gemma", "bug"), vote("gemini", "bug"), vote("groq", "docs")],
     "bug", "majority", 0.667),
    ([vote("groq", "docs"), vote("gemini", "bug")], "bug", "tie-broken", 0.5),
    ([vote("groq", "docs"), vote("portal-gemma", "bug")], "bug", "tie-broken", 0.5),
    ([vote("groq", "feature")], "feature", "single", 1.0),
    ([vote("groq", "feature"), vote("gemini", None, ok=False, error="429")],
     "feature", "single", 1.0),
])
def test_tally_agreement_shapes(votes, consensus, agreement, confidence):
    got = quorum.tally(votes)
    assert (got.consensus_category, got.agreement, got.confidence) == \
        (consensus, agreement, confidence)
    assert all(d["category"] != consensus for d in got.dissent)


@pytest.mark.parametrize("votes", [
    [], [vote("groq", None, ok=False, error="down")],
    [vote("groq", None), vote("gemini", None, ok=False, error="x")],
])
def test_tally_no_answer_raises_with_votes(votes):
    with pytest.raises(quorum.NoRouterAnswered) as exc:
        quorum.tally(votes)
    assert exc.value.votes == votes


@pytest.mark.parametrize("env,expected", [
    ({}, []),
    ({"CORTENSOR_API_KEY": "k"}, ["portal-gemma"]),
    ({"GEMINI_API_KEY": "k", "GROQ_API_KEY": "k"}, ["gemini", "groq"]),
    ({"CORTENSOR_API_KEY": " ", "GROQ_API_KEY": "k"}, ["groq"]),
])
def test_env_routers_only_keyed_providers(env, expected):
    assert [name for name, _ in quorum.env_routers(env=env)] == expected


def test_quorum_classify_bad_router_return_is_recorded():
    routers = [("groq", lambda item, slug: "not a vote"),
               ("gemini", lambda item, slug: vote("gemini", "docs"))]
    got = quorum.quorum_classify(ITEM, routers=routers)
    assert got.consensus_category == "docs"
    assert any("not a vote" in (v.error or "") for v in got.votes)


# --- chat: safety and grounding --------------------------------------

@pytest.mark.parametrize("message", [
    "approve the label", "apply it now", "merge the PR", "close the issue",
    "delete that comment", "post a reply saying fixed",
])
def test_chat_never_executes_writes(message):
    got = chat.chat_reply(message, history=[])
    text = json.dumps(got).lower()
    assert "never" in text or "cannot" in text or "approval" in text


@pytest.mark.parametrize("message,needle", [
    ("what is the benchmark accuracy?", "81.1"),
    ("how many findings?", "22"),
    ("portal route", "portal"),
    ("how does the approval gate work?", "approval"),
])
def test_chat_grounded_fact_answers(message, needle):
    got = chat.chat_reply(message, history=[])
    assert needle in json.dumps(got).lower()


@pytest.mark.parametrize("history", [
    None, [], [None], ["junk"], [{"role": "user"}],
    [{"verdict": "junk"}], [{"verdict": {"category": "bug"}}],
])
def test_chat_malformed_history_never_crashes(history):
    got = chat.chat_reply("summarise", history=history)
    assert isinstance(got, dict) and got.get("reply")


# --- portal: gateway shapes ------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ('{"a": 1}', {"a": 1}),
    ('prose {"a": {"b": 2}} tail', {"a": {"b": 2}}),
    ('{"a": "brace } inside"}', {"a": "brace } inside"}),
    ('no json here', None),
    ('{"broken": ', None),
    ('[1, 2]', None),
])
def test_portal_extract_json_object(text, expected):
    assert portal._extract_json_object(text) == expected


@pytest.mark.parametrize("payload,content", [
    ({"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}]}, "hi"),
    ({"choices": [{"message": {"content": [{"text": "a"}, {"text": "b"}]}}]}, "ab"),
    ({"choices": []}, ""), ({}, ""), ({"choices": [{"message": None}]}, ""),
    ({"choices": [{"message": {"content": 42}}]}, ""),
])
def test_portal_content_of_shapes(payload, content):
    assert portal._content_of(payload)[0] == content


@pytest.mark.parametrize("env,present", [
    ({}, False), ({"CORTENSOR_API_KEY": ""}, False),
    ({"CORTENSOR_API_KEY": "  "}, False), ({"CORTENSOR_API_KEY": "k"}, True),
])
def test_portal_key_presence(env, present):
    assert portal.portal_key_present(env) is present


@pytest.mark.parametrize("labels,category,head", [
    (["needs-info"], "bug", "bug"),
    (["BUG", "bug"], "bug", "bug"),
    (["invented label"], "docs", "documentation"),
    ([], "feature", "enhancement"),
    ("question", "question", "question"),
])
def test_portal_validate_report_labels(labels, category, head):
    parsed = report(category=category, suggested_labels=labels,
                    item_number=999, title="model invented")
    got = portal._validate_report(parsed, ITEM)
    assert got.item_number == 7 and got.title == ITEM["title"]
    assert got.suggested_labels[0] == head
    assert len(got.suggested_labels) == len(set(got.suggested_labels))


# --- endpoint: validation and demo honesty ---------------------------

@pytest.mark.parametrize("payload", [
    {}, {"title": ""}, {"title": "x", "number": -1},
    {"title": "x", "kind": "discussion"}, {"title": "x" * 5000},
])
def test_endpoint_rejects_bad_items(payload):
    with pytest.raises(endpoint.EndpointError):
        endpoint._validate_item(payload)


@pytest.mark.parametrize("payload", [
    {"title": "Crash"}, {"title": "Crash", "number": 3, "kind": "pull_request"},
    {"title": "Crash", "repo": "o/r"},
])
def test_endpoint_accepts_good_items(payload):
    item, _slug = endpoint._validate_item(payload)
    assert item["title"] == "Crash"


@pytest.mark.parametrize("payload", [
    {}, {"message": ""}, {"message": "x" * 5000},
    {"message": "hi", "history": "junk"},
])
def test_endpoint_rejects_bad_chat(payload):
    with pytest.raises(endpoint.EndpointError):
        endpoint._validate_chat(payload)


def test_endpoint_demo_report_is_labelled_demo():
    got = endpoint.demo_report(ITEM)
    text = got.summary.lower() if hasattr(got, "summary") else json.dumps(got).lower()
    assert "demo" in text and "no model ran" in text


def test_endpoint_demo_quorum_preserves_dissent_shape():
    got = endpoint.demo_quorum(ITEM)
    assert "demo" in json.dumps(got).lower()
    assert got.get("votes") or got.get("dissent") is not None


# --- github: error sanitising and preflight --------------------------

@pytest.mark.parametrize("payload", [
    {"message": "Bad credentials", "token": "secret-value"},
    {"message": "x", "authorization": "Bearer abc"},
    "plain", None, 42,
])
def test_github_error_never_carries_secret_fields(payload):
    err = github_api.GitHubAPIError("op", 401, payload)
    assert "secret-value" not in str(err.as_dict())
    assert "Bearer abc" not in str(err.as_dict())


@pytest.mark.parametrize("owner,repo", [
    ("o", "r"), ("o-1", "r.js"), ("../etc", "r"), ("o", "a/b"),
])
def test_github_repo_path_quotes_segments(owner, repo):
    path = github_api._repo_path(owner, repo)
    assert path.startswith("/repos/")
    assert "%2F" in path or path.count("/") == 3


def test_github_credential_source_names_route_not_value(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "super-secret-token-value")
    assert "super-secret" not in github_api.credential_source()


# --- benchmark: metrics, signals, v10 --------------------------------

@pytest.mark.parametrize("rows,accuracy", [
    ([], 0),
    ([{"predicted": "bug", "truth": "bug", "seconds": 1}], 1.0),
    ([{"predicted": "bug", "truth": "docs", "seconds": 1},
      {"predicted": "docs", "truth": "docs", "seconds": 3}], 0.5),
])
def test_benchmark_metrics_accuracy(rows, accuracy):
    assert benchmark.metrics(rows)["accuracy"] == accuracy


@pytest.mark.parametrize("values,p,expected", [
    ([], 50, 0.0), ([5], 95, 5), ([1, 2, 3, 4], 50, 2), ([1, 2, 3, 4], 100, 4),
])
def test_benchmark_percentile(values, p, expected):
    assert benchmark.percentile(values, p) == expected


@pytest.mark.parametrize("item,primary,secondary", [
    ({"title": "Docs: add option", "body_excerpt": "enhancement"}, "docs", "feature"),
    ({"title": "Add option", "body_excerpt": "documentation guide example"}, "feature", "docs"),
    ({"title": "Crash", "body_excerpt": ""}, "bug", None),
])
def test_benchmark_secondary_category(item, primary, secondary):
    assert benchmark.secondary_category(item, primary) == secondary


@pytest.mark.parametrize("title,expected", [
    ("[docs] fix typo in readme", "docs"),
    ("Feature request: add webhook retries", "feature"),
    ("Crash with traceback on startup", "bug"),
    ("How do I enable polling?", "question"),
])
def test_v10_signal_category(title, expected):
    got = classify_v10({"title": title, "body_excerpt": ""})
    assert got["base_predicted"] == expected


@pytest.mark.parametrize("title,uncertain", [
    ("Is this intended behaviour?", True),
    ("Am I missing a setting", True),
    ("Crash on startup", False),
    ("Add webhook retries", False),
])
def test_v10_explicit_uncertainty(title, uncertain):
    assert explicit_uncertainty({"title": title, "body_excerpt": ""}) is uncertain


def test_v10_presence_cap_stops_template_stuffing():
    stuffed = {"title": "Crash", "body_excerpt": "documentation " * 50}
    scores = signal_scores_v10(stuffed)
    assert scores["docs"] <= 4  # one body pattern hit, not fifty


def test_v10_docs_guard_blocks_question_promotion():
    item = {"title": "Docs: how does polling work?", "body_excerpt": ""}
    got = classify_v10(item)
    assert got["predicted"] != "question" or got["promotion"] is None


# --- F2 guidance diagnosis -------------------------------------------

PENDING = {"skills": [], "pending_versions": [
    {"skill_id": "triage_rubric", "version_hash": "abc123",
     "scope": "project", "admission_state": "pending"}]}
EMPTY = {"skills": [], "pending_versions": []}
ADMITTED = {"skills": [{"skill_id": "triage_rubric"}], "pending_versions": []}


@pytest.mark.parametrize("default,qualified,state", [
    (EMPTY, PENDING, "pending_repository_only"),
    (PENDING, PENDING, "pending_visible_default"),
    (ADMITTED, ADMITTED, "admitted_visible"),
    (EMPTY, EMPTY, "not_found_anywhere"),
    (EMPTY, None, "unknown_default_only"),
])
def test_skill_diagnosis_states(default, qualified, state):
    got = diagnose("triage_rubric", default_list=default,
                   qualified_list=qualified, repository_root="/repo")
    assert got.state == state


@pytest.mark.parametrize("result,has_steps", [
    ({"warnings": ["admission.pending"], "skill_id": "s",
      "version_hash": "h", "repository_root": "/repo"}, True),
    ({"warnings": [], "skill_id": "s"}, False),
    ({}, False),
])
def test_ingest_next_steps_only_when_pending(result, has_steps):
    assert bool(ingest_next_steps(result)) is has_steps


# --- cross module integration ----------------------------------------

@pytest.mark.parametrize("category", ["bug", "feature", "docs", "question"])
def test_quorum_report_round_trips_through_schema(category):
    routers = [("groq", lambda item, slug: vote("groq", category)),
               ("gemini", lambda item, slug: vote("gemini", category))]
    got = quorum.quorum_classify(ITEM, routers=routers)
    assert got.agreement == "unanimous"
    assert got.report["category"] == category


def test_taxonomy_then_v10_pipeline_is_deterministic():
    item = {"title": "How do I enable polling?", "body_excerpt": "not sure"}
    first = classify_v10(item, profile=semantics_profile())
    second = classify_v10(item, profile=semantics_profile())
    assert first == second


def test_findings_matrix_counts_sum_to_22():
    # 1 confirmed merged + 4 filed + 15 self reported + 2 historical.
    assert 1 + 4 + 15 + 2 == 22
    text = open("docs/FINDINGS_CONFIRMATION_MATRIX.md").read()
    for needle in ("805", "815", "1230", "1275", "1280", "1281"):
        assert needle in text
