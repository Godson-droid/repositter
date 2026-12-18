"""Hardening and property tests: quorum, chat, taxonomy, endpoint,
GitHub guards, benchmark and portal failure shapes, relay pacing.

Each test sweeps a family of cases (all vote combinations, malformed
history shapes, threshold boundaries, retry matrices) rather than one
example, so coverage grows without count inflation. No network: HTTP
handlers run on loopback with injected fakes, provider calls are fakes.
"""

from __future__ import annotations

import io
import itertools
import json
import random
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from http.server import ThreadingHTTPServer

import pytest

from repositter import benchmark, chat, endpoint, github_api, portal, quorum
from repositter import relay, taxonomy, tools, triage
from repositter.quorum import RouterVote, quorum_classify, tally
from repositter.schemas import TriageReport

CATEGORIES = ("bug", "feature", "docs", "question")
ROUTERS = ("portal-gemma", "gemini", "groq")


def _vote(router, category, ok=True, error=None, report=None):
    return RouterVote(
        router=router, model="m", ok=ok, category=category,
        seconds=0.5, error=error,
        report=report if report is not None
        else ({"category": category, "from": router} if ok else None))


# --- Quorum tally: exhaustive vote combinations ----------------------------

def test_tally_invariants_over_all_three_router_combinations():
    for combo in itertools.product(CATEGORIES, repeat=3):
        votes = [_vote(r, c) for r, c in zip(ROUTERS, combo)]
        result = tally(votes)
        counts = Counter(combo)
        top = max(counts.values())
        leaders = [c for c, n in counts.items() if n == top]
        assert result.confidence == round(top / 3, 3)
        # Dissent is exactly the answered non consensus votes, in order.
        assert [d["router"] for d in result.dissent] == [
            r for r, c in zip(ROUTERS, combo)
            if c != result.consensus_category]
        if len(leaders) == 1:
            assert result.consensus_category == leaders[0]
            assert result.agreement == (
                "unanimous" if top == 3 else "majority")
        else:
            # Tie: highest precedence router's category wins, stated.
            assert result.agreement == "tie-broken"
            assert result.consensus_category == combo[0]
        # Permuting vote order never changes the outcome: precedence,
        # not arrival order, breaks ties.
        for perm in itertools.permutations(votes):
            again = tally(list(perm))
            assert again.consensus_category == result.consensus_category
            assert again.agreement == result.agreement
            assert again.confidence == result.confidence


def test_tally_with_failures_and_unanswered_votes():
    # Every subset of routers failing: consensus comes only from the
    # answered votes and failures stay visible in the vote list.
    for failed in itertools.chain.from_iterable(
            itertools.combinations(ROUTERS, k) for k in range(3)):
        votes = [
            _vote(r, None, ok=False, error="HTTP 503") if r in failed
            else _vote(r, "docs")
            for r in ROUTERS]
        result = tally(votes)
        answered = 3 - len(failed)
        assert result.consensus_category == "docs"
        assert result.agreement == (
            "unanimous" if answered > 1 else "single")
        assert result.confidence == 1.0
        assert len(result.votes) == 3
        assert result.dissent == []
    # ok=True with no category is not an answer.
    result = tally([_vote("groq", None), _vote("gemini", "bug")])
    assert (result.consensus_category, result.agreement) == ("bug", "single")
    # Nothing answered, including the empty ballot, raises with reasons.
    with pytest.raises(RuntimeError, match="no router answered"):
        tally([])
    with pytest.raises(RuntimeError, match="groq: HTTP 429"):
        tally([_vote("groq", None, ok=False, error="HTTP 429")])


def test_tally_winner_report_prefers_portal_then_first_winner():
    votes = [_vote("groq", "bug"), _vote("portal-gemma", "bug"),
             _vote("gemini", "docs")]
    assert tally(votes).report["from"] == "portal-gemma"
    votes = [_vote("gemini", "bug"), _vote("groq", "bug"),
             _vote("portal-gemma", "docs")]
    assert tally(votes).report["from"] == "gemini"
    # Public votes never carry the full report; the result carries one.
    public = tally(votes).public()
    assert all("report" not in v for v in public["votes"])
    assert public["report"]["from"] == "gemini"


def test_quorum_classify_raising_router_is_recorded_not_fatal():
    def boom(item, slug):
        raise RuntimeError("provider exploded")

    result = quorum_classify(
        {"number": 1, "kind": "issue", "title": "t"},
        routers=[("gemini", lambda i, s: _vote("gemini", "bug")),
                 ("groq", boom),
                 ("portal-gemma", lambda i, s: _vote("portal-gemma", "bug"))])
    assert result.consensus_category == "bug"
    failed = [v for v in result.votes if not v.ok]
    assert len(failed) == 1 and failed[0].router == "groq"
    assert "provider exploded" in failed[0].error
    # Every router raising is a quorum failure naming each router.
    with pytest.raises(RuntimeError) as excinfo:
        quorum_classify({"number": 1},
                        routers=[("gemini", boom), ("groq", boom)])
    assert "gemini" in str(excinfo.value)
    assert "groq" in str(excinfo.value)
    with pytest.raises(RuntimeError, match="no router answered"):
        quorum_classify({"number": 1}, routers=[])


def test_quorum_deadline_all_slow_raises_with_deadline_reasons():
    def slow(item, slug):
        time.sleep(0.6)
        return _vote("groq", "bug")

    started = time.time()
    with pytest.raises(RuntimeError, match="deadline exceeded"):
        quorum_classify({"number": 1},
                        routers=[("gemini", slow), ("groq", slow)],
                        deadline_seconds=0.1)
    assert time.time() - started < 0.5


def test_default_routers_portal_only_with_key_and_precedence_order():
    names = [name for name, _ in quorum.default_routers(include_portal=True)]
    assert names == ["portal-gemma", "gemini", "groq"]
    names = [name for name, _ in quorum.default_routers(include_portal=False)]
    assert names == ["gemini", "groq"]


def test_router_vote_error_is_truncated():
    class Exploding:
        def classify(self, **kwargs):
            raise RuntimeError("x" * 5000)

    vote = quorum._portal_vote(
        {"number": 1, "kind": "issue", "title": "t"}, "o/r",
        classifier=Exploding())
    assert vote.ok is False
    assert len(vote.error) <= 200
    vote = quorum._provider_vote(
        "groq", "groq", "m", {"number": 1}, "o/r", classifier=Exploding())
    assert vote.ok is False
    assert len(vote.error) <= 200


# --- Chat: malformed history, write refusal, bounded classify --------------

def _verdict(category="bug", dissent=None, labels=None):
    return {
        "consensus_category": category, "agreement": "majority",
        "confidence": 0.667,
        "votes": [{"router": "gemini", "model": "g", "ok": True,
                   "category": category, "seconds": 1.0}],
        "dissent": dissent or [],
        "report": {"summary": "s", "suggested_labels": labels or [category],
                   "suggested_next_action": "n"},
    }


def test_chat_survives_malformed_history_shapes():
    histories = [
        None, [], "junk", 42, [None, "junk", 42, []],
        [{"verdict": None}], [{"verdict": "bug"}], [{"verdict": {}}],
        [{"verdict": {"consensus_category": "bug", "votes": "junk",
                      "dissent": "junk", "report": "junk"}}],
        [{"verdict": {"consensus_category": "bug",
                      "votes": [{"ok": True}, "junk", None],
                      "dissent": [{"router": "groq"}, None],
                      "report": {}}}],
        [{"correction": {}}, {"correction": {"verdict_index": 1}}],
        [{"note": 123}, {"note": None}, {"note": ["x"]}],
        [{"verdict": _verdict()}, {"correction": {"x": 1}}],
    ]
    messages = [
        "why?", "compare the verdicts", "who dissented?",
        "what label is held?", "summarise the conversation so far",
        "what did i ask you to remember?", "explain the first verdict",
        "benchmark?", "help",
    ]
    for history in histories:
        for message in messages:
            out = chat.chat_reply(message, history,
                                  classify_fn=lambda item: _verdict())
            assert out["ok"] is True
            assert isinstance(out["reply"], str) and out["reply"]


def test_chat_write_intents_never_classify_or_execute():
    calls = []

    def classify_fn(item):
        calls.append(item)
        return _verdict()

    for message in [
            "apply the label now", "approve this write",
            "label it bug and post the comment",
            "execute the held proposal please"]:
        out = chat.chat_reply(message, [{"verdict": _verdict()}],
                              classify_fn=classify_fn)
        assert out["intent"] in ("gate", "help"), message
        assert "never" in out["reply"].lower() or \
            "cannot" in out["reply"].lower()
    assert calls == []
    # A correction with no verdict fabricates nothing.
    out = chat.chat_reply("actually it is a feature", [],
                          classify_fn=classify_fn)
    assert out["intent"] != "correction"
    assert "correction" not in out


def test_chat_classify_payload_is_bounded_and_split():
    seen = {}

    def classify_fn(item):
        seen.update(item)
        return _verdict("docs")

    out = chat.chat_reply(
        "classify: " + "T" * 500 + "\n" + "B" * 9000,
        classify_fn=classify_fn)
    assert out["intent"] == "classify"
    assert len(seen["title"]) <= 200
    assert len(seen["body_excerpt"]) <= 3000
    # A long paste without the classify prefix is treated as an issue,
    # still bounded.
    out = chat.chat_reply("x" * 5000, classify_fn=classify_fn)
    assert out["intent"] == "classify"
    assert len(seen["title"]) <= 200


def test_chat_label_fallbacks_and_stale_correction():
    # No suggested labels: the consensus category is the held label.
    history = [{"verdict": _verdict("docs", labels=[])}]
    out = chat.chat_reply("what label is held?", history)
    assert "docs" in out["reply"]
    # A correction recorded against verdict 1 does not relabel verdict 2.
    history = [
        {"verdict": _verdict("docs")},
        {"correction": {"verdict_index": 1, "from_category": "docs",
                        "to_category": "feature"}},
        {"verdict": _verdict("bug")},
    ]
    out = chat.chat_reply("what label is held?", history)
    assert "bug" in out["reply"]
    assert "feature" not in out["reply"]


def test_chat_note_intent_does_not_swallow_fact_questions():
    out = chat.chat_reply("remember the benchmark accuracy")
    assert out["intent"] == "benchmark"
    out = chat.chat_reply("note: polling goes to infra")
    assert out["intent"] == "note"
    # Notes are conversation local: a fresh history has none.
    out = chat.chat_reply("what did i ask you to remember?", [])
    assert "not left any notes" in out["reply"]


# --- Taxonomy: Wilson bounds, thresholds, precedence, immutability ---------

def test_wilson_lower_bounds_monotonic_and_clamped():
    for n in (1, 5, 20, 50, 200):
        values = [taxonomy.wilson_lower(k, n) for k in range(n + 1)]
        assert all(0.0 <= v <= 1.0 for v in values)
        assert values == sorted(values)  # monotonic in k
    # Same rate, more evidence: the lower bound rises toward the rate.
    assert taxonomy.wilson_lower(6, 10) < taxonomy.wilson_lower(60, 100)
    assert taxonomy.wilson_lower(60, 100) < 0.60
    # Out of range counts clamp instead of raising a math domain error.
    assert taxonomy.wilson_lower(30, 20) == taxonomy.wilson_lower(20, 20)
    assert taxonomy.wilson_lower(-3, 20) == taxonomy.wilson_lower(0, 20)
    assert taxonomy.wilson_lower(0, 0) == 0.0


def test_profile_rates_sum_and_empty_profile():
    rows = [{"number": i, "title": "t", "category": c}
            for i, c in enumerate(
                ["bug"] * 5 + ["feature"] * 3 + ["docs"] * 2)]
    profile = taxonomy.build_semantics_profile("o/r", rows)
    assert abs(sum(profile["prior"].values()) - 1.0) < 0.001
    for cell in profile["cells"].values():
        assert abs(sum(cell["rates"].values()) - 1.0) < 0.001
    empty = taxonomy.build_profile("o/r", [])
    assert empty["n"] == 0 and empty["feature_rate"] == 0
    assert taxonomy.promote({"title": "Docs: x"}, "docs", "feature",
                            empty)[2] is None
    surface = taxonomy.build_surface_profile("o/r", "docs_surface", [])
    assert surface["n"] == 0
    assert all(v == 0 for v in surface["rates"].values())


def test_promote_threshold_boundaries_are_exact():
    item = {"title": "Docs: caching example"}

    def profile(feature_count, total):
        rows = ([{"number": i, "title": "Docs: x", "category": "feature"}
                 for i in range(feature_count)]
                + [{"number": 100 + i, "title": "Docs: y",
                    "category": "bug"}
                   for i in range(total - feature_count)])
        return taxonomy.build_profile("o/r", rows)

    # n below MIN_N never promotes, even at a 100 percent rate.
    assert taxonomy.promote(item, "docs", "feature", profile(19, 19))[2] \
        is None
    # Rate below MIN_RATE never promotes.
    assert taxonomy.promote(item, "docs", "feature", profile(11, 20))[2] \
        is None
    # Rate at the threshold but Wilson lower not above 0.50: no fire.
    edge = profile(12, 20)
    assert edge["feature_rate"] == 0.60
    assert edge["feature_wilson_lower"] <= 0.50
    assert taxonomy.promote(item, "docs", "feature", edge)[2] is None
    # Comfortably past every threshold: fires with evidence recorded.
    primary, secondary, record = taxonomy.promote(
        item, "docs", "feature", profile(40, 50))
    assert (primary, secondary) == ("feature", "docs")
    assert record["profile_n"] == 50
    # Non boundary pairs never promote regardless of evidence.
    strong = profile(50, 50)
    assert taxonomy.promote(item, "bug", "feature", strong)[2] is None
    assert taxonomy.promote(item, "docs", "docs", strong)[2] is None
    assert taxonomy.promote(item, "docs", None, strong)[2] is None


def test_promote_v5_v6_reverse_directions_and_wrong_surface():
    question = taxonomy.build_surface_profile(
        "o/r", "question_surface",
        [{"number": i, "category": "question"} for i in range(30)])
    bug_surface = taxonomy.build_surface_profile(
        "o/r", "question_surface",
        [{"number": i, "category": "bug"} for i in range(30)])
    item = {"title": "Is polling supported?"}
    # Question primary demotes only on bug or feature surface evidence.
    assert taxonomy.promote_v5(
        item, "question", None, {"question_surface": bug_surface})[:2] \
        == ("bug", "question")
    assert taxonomy.promote_v5(
        item, "question", None, {"question_surface": question})[2] is None
    # Evidence filed under the wrong surface key never fires.
    assert taxonomy.promote_v5(
        item, "feature", "question", {"docs_surface": question},
        question_intent=True)[2] is None
    # Without question intent the question promotion is gated off.
    assert taxonomy.promote_v5(
        item, "feature", "question", {"question_surface": question},
        question_intent=False)[2] is None
    # V6: question primary demotes on symptom surface evidence only.
    symptom = taxonomy.build_surface_profile(
        "o/r", "symptom_uncertainty_surface",
        [{"number": i, "category": "docs"} for i in range(30)])
    assert taxonomy.promote_v6(
        item, "question", None,
        {"symptom_uncertainty_surface": symptom})[:2] == ("docs", "question")
    assert taxonomy.promote_v6(
        item, "question", None, {"question_surface": symptom})[2] is None


def test_surface_cell_precedence_and_secondary_vetoes():
    cases = [
        ({"title": "Please add support for retries",
          "body_excerpt": "docs example"}, "explicit_change"),
        ({"title": "Docs: how does polling work",
          "body_excerpt": ""}, "docs_surface"),
        ({"title": "How do I enable polling?",
          "body_excerpt": ""}, "interrogative"),
        ({"title": "Crash on save",
          "body_excerpt": "traceback, expected saved actual lost"},
         "symptom_spec"),
        ({"title": "setting not honored",
          "body_excerpt": "is this intended?"}, "symptom_uncertainty"),
        ({"title": "Weekly digest",
          "body_excerpt": "announcement"}, "other"),
    ]
    for item, cell in cases:
        assert taxonomy.surface_cell(item) == cell, item
    # Secondary question proposal vetoes.
    assert taxonomy.secondary_question_proposal(
        {"title": "How do I?", "body_excerpt": ""}, "question") is None
    assert taxonomy.secondary_question_proposal(
        {"title": "How do I?", "body_excerpt": ""}, "other") is None
    assert taxonomy.secondary_question_proposal(
        {"title": "flag not honored", "body_excerpt": "is this intended?"},
        "bug") == "question"


def test_apply_correction_is_immutable_and_renormalizes():
    rows = [{"number": i, "title": "setting not honored",
             "body_excerpt": "is this intended?", "category": "bug"}
            for i in range(10)]
    profile = taxonomy.build_semantics_profile("o/r", rows)
    before = json.dumps(profile, sort_keys=True)
    updated = taxonomy.apply_correction(
        profile, {"repo": "o/r", "cell": "brand_new_cell",
                  "to_category": "question"})
    assert json.dumps(profile, sort_keys=True) == before  # untouched
    assert updated["cells"]["brand_new_cell"]["n"] == 1
    assert updated["corrections_applied"] == 1
    assert abs(sum(updated["prior"].values()) - 1.0) < 0.001
    # A correction with no repo named applies; a foreign repo never does.
    assert taxonomy.apply_correction(
        profile, {"cell": "other", "to_category": "docs"}
    )["corrections_applied"] == 1


# --- Endpoint: config, validation, scrubbing, fallback chain ---------------

def _config(**overrides):
    base = dict(env={}, rate_limit_per_minute=1000,
                chat_rate_limit_per_minute=1000,
                global_rate_limit_per_minute=1000,
                static_dir=None)
    base.update(overrides)
    return endpoint.EndpointConfig(**base)


def test_endpoint_config_env_clamps_and_cors_dedupes():
    cfg = endpoint.EndpointConfig.from_env({
        "REPOSSITTER_RATE_LIMIT_PER_MINUTE": "999999",
        "REPOSSITTER_MAX_BODY_BYTES": "10",
        "REPOSSITTER_CLASSIFY_DEADLINE_SECONDS": "garbage",
        "REPOSSITTER_CORS_ORIGINS":
            "https://godson-droid.github.io/, https://example.com",
        "REPOSSITTER_TRUST_PROXY": "yes",
    })
    assert cfg.rate_limit_per_minute == 10000
    assert cfg.max_body_bytes == 1024
    assert cfg.classify_deadline_seconds == 150
    assert cfg.cors_origins == (
        "https://godson-droid.github.io", "https://example.com")
    assert cfg.trust_proxy is True
    assert cfg.providers_configured() == {
        "portal-gemma": False, "gemini": False,
        "groq": False, "openrouter": False}


def test_endpoint_scrub_secrets_nested_and_short_values_kept():
    env = {"GROQ_API_KEY": "sk-live-secret-value", "GEMINI_API_KEY": "tiny"}
    payload = {"a": "key is sk-live-secret-value ok",
               "b": ["sk-live-secret-value", {"c": "tiny"}],
               "n": 42, "none": None}
    scrubbed = endpoint.scrub_secrets(payload, env)
    assert "sk-live-secret-value" not in json.dumps(scrubbed)
    assert scrubbed["b"][1]["c"] == "tiny"  # too short to be a secret
    assert scrubbed["n"] == 42 and scrubbed["none"] is None
    assert endpoint.scrub_secrets("plain", {}) == "plain"


def test_endpoint_validate_item_bounds_and_repo_sanitising():
    item, repo = endpoint._validate_item({
        "title": "  Crash  ", "kind": "PR", "number": "12",
        "repo": "owner/repo", "body": "b" * 9000,
        "labels": ["x" * 100] * 30, "author": "a" * 200})
    assert item["kind"] == "pull_request"
    assert item["number"] == 12
    assert item["title"] == "Crash"
    assert len(item["body_excerpt"]) == 6000
    assert len(item["labels"]) == 20
    assert all(len(label) == 60 for label in item["labels"])
    assert repo == "owner/repo"
    # A repo slug that is not owner/repo is replaced, never passed on.
    for bad_repo in ["../../etc", "owner/repo/extra", "owner repo", ""]:
        _, repo = endpoint._validate_item(
            {"title": "t", "repo": bad_repo})
        assert repo == "unknown/unknown", bad_repo
    for payload in [{"title": " "},
                    {"title": "t", "kind": "discussion"},
                    {"title": "t", "number": "abc"},
                    {"title": "t", "number": -1},
                    {"title": "t", "number": 10**9}]:
        with pytest.raises(endpoint.EndpointError) as excinfo:
            endpoint._validate_item(payload)
        assert excinfo.value.status == 400


def test_endpoint_validate_chat_bounds_history():
    message, history = endpoint._validate_chat({
        "message": "m" * 4000,
        "history": [{"note": str(i)} for i in range(50)]})
    assert len(message) == 4000
    assert len(history) == 20  # only the recent turns are kept
    assert history[-1] == {"note": "49"}
    # Oversize message, oversize or malformed history: stated 400s,
    # never silent truncation of a maintainer instruction.
    for payload in [{"message": "m" * 4001},
                    {"message": ""},
                    {"message": 42},
                    {"message": "hi", "history": {"note": "x"}},
                    {"message": "hi", "history": ["junk"]},
                    {"message": "hi",
                     "history": [{"note": "x"}] * 51}]:
        with pytest.raises(endpoint.EndpointError) as excinfo:
            endpoint._validate_chat(payload)
        assert excinfo.value.status == 400


def _report_obj(category="bug"):
    return TriageReport(
        item_number=1, item_kind="issue", title="t", category=category,
        priority="high", summary="s", suggested_labels=["bug"],
        suggested_next_action="n")


class _FakeProvider:
    def __init__(self, category=None, error=None):
        self.category = category
        self.error = error
        self.calls = 0

    def classify(self, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return benchmark.ClassifyOutcome(
            report=_report_obj(self.category), seconds=0.1,
            prompt_tokens=10, completion_tokens=5, model="fake")


def test_endpoint_classify_fallback_chain_records_attempts():
    item = {"number": 1, "kind": "issue", "title": "t",
            "body_excerpt": "b", "labels": [], "author": "",
            "created_at": "", "comments": 0}
    failing = _FakeProvider(error=RuntimeError("capacity 503"))
    working = _FakeProvider(category="docs")
    out = endpoint.classify_item(
        item, "o/r", env={},
        providers=[("gemini", failing), ("groq", working)])
    assert out["ok"] is True
    assert out["route"] == "groq"
    assert out["fallback_used"] is True
    assert [a["ok"] for a in out["route_attempts"]] == [False, True]
    assert "capacity 503" in out["route_attempts"][0]["error"]
    # Every provider failing is a 502 with the attempts attached.
    with pytest.raises(endpoint.EndpointError) as excinfo:
        endpoint.classify_item(
            item, "o/r", env={},
            providers=[("gemini", failing), ("groq", failing)])
    assert excinfo.value.status == 502
    assert excinfo.value.code == "provider_unavailable"
    assert len(excinfo.value.detail["route_attempts"]) == 2
    # No key configured anywhere: a labelled demo verdict, never a
    # surrogate call and never presented as live.
    demo = endpoint.classify_item(item, "o/r", env={})
    assert demo["demo"] is True and demo["live"] is False


def test_endpoint_quorum_no_provider_and_secret_scrubbed():
    item = {"number": 1, "kind": "issue", "title": "Crash traceback"}
    # No router key: a clearly labelled demo verdict, never live.
    demo = endpoint.quorum_item(item, "o/r", env={})
    assert demo["demo"] is True and demo["live"] is False
    assert demo["mode"] == "demo"
    with pytest.raises(endpoint.EndpointError) as excinfo:
        endpoint.quorum_item(item, "o/r", env={}, demo_fallback=False)
    assert excinfo.value.status == 503

    def boom(item_, slug):
        raise RuntimeError("auth failed for sk-live-secret-value")

    env = {"GROQ_API_KEY": "sk-live-secret-value"}
    with pytest.raises(endpoint.EndpointError) as excinfo:
        endpoint.quorum_item(
            item, "o/r", env=env, deadline_seconds=5,
            routers=[("groq", boom)])
    assert excinfo.value.status == 502
    assert "sk-live-secret-value" not in str(excinfo.value)


def test_endpoint_rate_limiter_window_and_buckets():
    limiter = endpoint.RateLimiter()
    assert limiter.check("model", "1.2.3.4", 2) is None
    assert limiter.check("model", "1.2.3.4", 2) is None
    retry = limiter.check("model", "1.2.3.4", 2)
    assert retry is not None and retry >= 1
    # A different client and a different bucket are unaffected.
    assert limiter.check("model", "5.6.7.8", 2) is None
    assert limiter.check("chat", "1.2.3.4", 2) is None
    # Hits older than the window expire.
    limiter._hits[("model", "9.9.9.9")] = endpoint.deque(
        [time.monotonic() - 120])
    assert limiter.check("model", "9.9.9.9", 1) is None


def test_endpoint_health_states_limits_and_no_keys():
    health = endpoint.health_payload(_config())
    assert health["ok"] is True
    assert health["live"] is False
    assert health["keys_in_browser"] is False
    assert "approval gate" in health["github_writes"]
    assert health["limits"]["max_body_bytes"] == 65536
    assert not any(health["providers_configured"].values())


# --- Endpoint over real loopback HTTP ---------------------------------------

class _Server:
    def __enter__(self):
        self.calls = []
        handler = endpoint.make_handler(
            classify_fn=lambda item, repo: (
                self.calls.append(("classify", item, repo)),
                {"ok": True, "route": "fake"})[1],
            quorum_fn=lambda item, repo: {"ok": True, "route": "quorum"},
            chat_fn=lambda message, history: {
                "ok": True, "intent": "help", "reply": "hi",
                "history_len": len(history)},
            config=_config())
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        return self

    def __exit__(self, *args):
        self.server.shutdown()

    def request(self, path, method="GET", body=None, headers=None):
        data = body if isinstance(body, bytes) else (
            json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                return res.status, res.headers, json.loads(
                    res.read() or b"{}")
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            return exc.code, exc.headers, json.loads(raw or b"{}")


def test_endpoint_http_routes_validation_and_cors_exact_host():
    with _Server() as srv:
        status, headers, payload = srv.request("/health")
        assert status == 200 and payload["ok"] is True
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["X-Frame-Options"] == "DENY"
        # Happy paths reach the injected functions with validated items.
        status, _, payload = srv.request(
            "/classify", "POST",
            {"title": "Crash", "repo": "o/r", "body": "boom"})
        assert status == 200 and payload["route"] == "fake"
        assert srv.calls[0][1]["title"] == "Crash"
        status, _, payload = srv.request(
            "/api/quorum", "POST", {"title": "Crash"})
        assert status == 200 and payload["route"] == "quorum"
        status, _, payload = srv.request(
            "/chat", "POST",
            {"message": "help", "history": [{"note": "x"}]})
        assert status == 200 and payload["history_len"] == 1
        status, _, _ = srv.request(
            "/chat", "POST", {"message": "help", "history": ["junk"]})
        assert status == 400
        # Validation failures are stated 400s and never reach classify.
        before = len(srv.calls)
        for body in [b"not json", b"[1,2]", {"title": ""},
                     {"title": "t", "number": "x"}]:
            status, _, payload = srv.request("/classify", "POST", body)
            assert status == 400 and payload["ok"] is False, body
            assert payload["error"], body
        assert len(srv.calls) == before
        # Oversize bodies are refused before parsing.
        status, _, payload = srv.request(
            "/classify", "POST", b"x" * 70000)
        assert status == 413 and payload["error"] == "body_too_large"
        # Unknown routes and wrong methods.
        assert srv.request("/nope", "POST", {})[0] == 404
        assert srv.request("/classify")[0] == 405
        # CORS: exact hosts only, lookalike suffixes are refused.
        for origin, allowed in [
                ("https://godson-droid.github.io", True),
                ("http://localhost:5173", True),
                ("http://127.0.0.1:8765", True),
                ("http://localhost.evil.example", False),
                ("http://127.0.0.1.evil.example", False),
                ("https://godson-droid.github.io.evil.example", False),
                ("https://evil.example", False)]:
            status, headers, _ = srv.request(
                "/health", headers={"Origin": origin})
            echoed = headers.get("Access-Control-Allow-Origin")
            assert (echoed == origin) is allowed, origin
        # Preflight from a refused origin is a stated 403.
        status, _, payload = srv.request(
            "/classify", "OPTIONS",
            headers={"Origin": "https://evil.example"})
        assert status == 403
        assert payload["error"] == "origin_not_allowed"


def test_endpoint_http_rate_limit_is_stated_429():
    handler = endpoint.make_handler(
        classify_fn=lambda item, repo: {"ok": True},
        quorum_fn=lambda item, repo: {"ok": True},
        chat_fn=lambda message, history: {"ok": True},
        config=_config(rate_limit_per_minute=1))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        def post():
            req = urllib.request.Request(
                base + "/classify",
                data=json.dumps({"title": "t"}).encode(), method="POST",
                headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as res:
                    return res.status, res.headers
            except urllib.error.HTTPError as exc:
                exc.read()
                return exc.code, exc.headers

        assert post()[0] == 200
        status, headers = post()
        assert status == 429
        assert int(headers["Retry-After"]) >= 1
    finally:
        server.shutdown()


# --- GitHub API guards --------------------------------------------------------

def test_github_paths_quote_every_segment(monkeypatch):
    calls = []

    def fake_request(method, path, body=None, auth=True, **kwargs):
        calls.append((method, path))
        return 200, [] if "/issues?" in path else {}

    monkeypatch.setattr(github_api, "_request", fake_request)
    github_api.get_repo("../../user", "x")
    github_api.list_open_items("own er", "re/po")
    github_api.add_labels("o", "r", "../../user", ["bug"])
    github_api.add_comment("o", "r", "1/../../user", "hi")
    github_api.create_issue("../o", "r", "t", "b")
    for _, path in calls:
        # No traversal segment survives into the request path.
        assert "/../" not in path
        assert " " not in path
    assert calls[0][1] == "/repos/..%2F..%2Fuser/x"
    assert calls[2][1] == "/repos/o/r/issues/..%2F..%2Fuser/labels"


def test_github_list_open_items_normalisation(monkeypatch):
    payload = [
        {"number": 3, "title": "PR", "body": None,
         "pull_request": {"url": "x"},
         "labels": [{"name": "bug"}], "user": {"login": "amy"},
         "created_at": "2026-01-01", "comments": 2,
         "html_url": "https://example/3"},
        {"number": 2, "title": "Issue", "body": "  " + "b" * 5000,
         "labels": [], "user": None},
        {"number": 1, "title": "Old", "body": "x"},
    ]
    monkeypatch.setattr(
        github_api, "_request", lambda *a, **k: (200, payload))
    items = github_api.list_open_items("o", "r", limit=2)
    assert [i["number"] for i in items] == [3, 2]
    assert items[0]["kind"] == "pull_request"
    assert items[0]["body_excerpt"] == ""
    assert items[1]["kind"] == "issue"
    assert len(items[1]["body_excerpt"]) == 1200
    assert items[1]["author"] == ""
    assert items[1]["comments"] == 0
    # Error status or a non list payload raises, never silently empties.
    monkeypatch.setattr(
        github_api, "_request", lambda *a, **k: (403, {"message": "no"}))
    with pytest.raises(RuntimeError, match="list_open_items"):
        github_api.list_open_items("o", "r")
    monkeypatch.setattr(
        github_api, "_request", lambda *a, **k: (200, {"not": "a list"}))
    with pytest.raises(RuntimeError, match="list_open_items"):
        github_api.list_open_items("o", "r")


def test_github_write_helpers_status_handling(monkeypatch):
    responses = iter([
        (422, {"message": "already exists"}),   # create_label passthrough
        (404, {"message": "not found"}),        # add_labels raises
        (204, None),                            # remove_label empty body
        (201, {"html_url": "https://example/c"}),  # add_comment
        (500, {"message": "boom"}),             # get_issue raises
    ])
    monkeypatch.setattr(
        github_api, "_request", lambda *a, **k: next(responses))
    assert github_api.create_label("o", "r", "bug") == 422
    with pytest.raises(RuntimeError, match="add_labels"):
        github_api.add_labels("o", "r", 1, ["bug"])
    assert github_api.remove_label("o", "r", 1, "bug") == {"labels": None}
    assert github_api.add_comment("o", "r", 1, "hi")["html_url"]
    with pytest.raises(RuntimeError, match="get_issue"):
        github_api.get_issue("o", "r", 1)


def test_github_request_error_payload_shapes(monkeypatch):
    class FakeOpener:
        def __init__(self, exc):
            self.exc = exc

        def open(self, request, timeout=60):
            raise self.exc

    def http_error(code, raw):
        return urllib.error.HTTPError(
            "https://api.github.com/x", code, "err", {}, io.BytesIO(raw))

    monkeypatch.setattr(github_api, "add_surrogate_to_request", None)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    # Non JSON error bodies are truncated, not echoed whole.
    monkeypatch.setattr(
        github_api, "_OPENER",
        FakeOpener(http_error(500, b"<html>" + b"x" * 5000)))
    status, payload = github_api._request("GET", "/repos/o/r")
    assert status == 500
    assert len(json.dumps(payload)) < 600
    # A write 401 never falls back to unauthenticated.
    monkeypatch.setattr(
        github_api, "_OPENER",
        FakeOpener(http_error(401, b'{"message":"Bad credentials"}')))
    status, _ = github_api._request(
        "POST", "/repos/o/r/issues/1/labels", {"labels": ["bug"]})
    assert status == 401


# --- Benchmark: label maps, provider routes, retry matrix, metrics ---------

def test_benchmark_label_maps_and_queries_consistent():
    versions = [
        (benchmark.LABEL_TO_CATEGORY, benchmark.LABEL_QUERIES),
        (benchmark.LABEL_TO_CATEGORY_V5, benchmark.LABEL_QUERIES_V5),
        (benchmark.LABEL_TO_CATEGORY_V6, benchmark.LABEL_QUERIES_V6),
    ]
    for mapping, queries in versions:
        assert set(mapping.values()) <= set(benchmark.CATEGORIES)
        for label, category in queries:
            assert mapping[label.lower()] == category, label
    # Later versions only extend the vocabulary, never remap a label.
    for label, category in benchmark.LABEL_TO_CATEGORY.items():
        assert benchmark.LABEL_TO_CATEGORY_V5[label] == category
        assert benchmark.LABEL_TO_CATEGORY_V6[label] == category
    for label, category in benchmark.LABEL_TO_CATEGORY_V5.items():
        assert benchmark.LABEL_TO_CATEGORY_V6[label] == category


def test_benchmark_provider_routes_credential_host_matches_url():
    for name, (url, credential, hosts, env_key, model) in \
            benchmark._PROVIDER_ROUTES.items():
        assert url.startswith("https://")
        assert hosts == [url.split("/")[2]]
        assert credential == f"custom.{name}"
        assert env_key.endswith("_API_KEY")
        assert model
    with pytest.raises(KeyError):
        benchmark.GroqClassifier(provider="nope")


def _http_error(code):
    return urllib.error.HTTPError(
        "https://example", code, "err", {}, io.BytesIO(b"{}"))


class _FakeResponse:
    def __init__(self, payload):
        self._raw = json.dumps(payload).encode()

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _classifier(opener, **kwargs):
    kwargs.setdefault("retry_wait", 0)
    return benchmark.GroqClassifier(opener=opener, **kwargs)


def _ok_payload(content=None, usage=None):
    if content is None:
        content = json.dumps({
            "item_number": 1, "item_kind": "issue", "title": "t",
            "category": "bug", "priority": "high", "summary": "s",
            "suggested_labels": ["bug"], "suggested_next_action": "n"})
    return {"id": "cmpl-1", "choices": [{"message": {"content": content}}],
            "usage": usage or {}}


def test_groq_classifier_retry_matrix(monkeypatch):
    monkeypatch.setattr(benchmark, "attach_credential",
                        lambda *a, **k: "environment")
    item = {"number": 1, "kind": "issue", "title": "t",
            "body_excerpt": "b" * 5000}
    # Retryable statuses and transport errors recover within attempts.
    for failures in [[_http_error(429)], [_http_error(503)],
                     [urllib.error.URLError("down")],
                     [_http_error(500), _http_error(502)]]:
        attempts = {"n": 0}

        def opener(req, timeout=None, failures=failures, attempts=attempts):
            attempts["n"] += 1
            if attempts["n"] <= len(failures):
                raise failures[attempts["n"] - 1]
            return _FakeResponse(_ok_payload(
                usage={"prompt_tokens": 11, "completion_tokens": 7}))

        outcome = _classifier(opener).classify(item=item, repo_slug="o/r")
        assert outcome.report.category == "bug"
        assert outcome.prompt_tokens == 11
        assert attempts["n"] == len(failures) + 1
    # A deterministic 400 surfaces immediately, no retry burn.
    attempts = {"n": 0}

    def opener400(req, timeout=None):
        attempts["n"] += 1
        raise _http_error(400)

    with pytest.raises(urllib.error.HTTPError):
        _classifier(opener400).classify(item=item, repo_slug="o/r")
    assert attempts["n"] == 1
    # Exhausted retries raise the last failure.
    def opener_down(req, timeout=None):
        raise urllib.error.URLError("down")

    with pytest.raises(urllib.error.URLError):
        _classifier(opener_down, max_attempts=2).classify(
            item=item, repo_slug="o/r")
    # Unusable content raises instead of fabricating a report.
    for payload in [_ok_payload(content="no json here"),
                    {"choices": []}, {"choices": [{"message": {}}]}]:
        with pytest.raises((ValueError, KeyError, IndexError)):
            _classifier(lambda req, timeout=None, p=payload:
                        _FakeResponse(p)).classify(
                            item=item, repo_slug="o/r")


def test_groq_classifier_request_shape_is_bounded(monkeypatch):
    monkeypatch.setattr(benchmark, "attach_credential",
                        lambda *a, **k: "environment")
    seen = {}

    def opener(req, timeout=None):
        seen["url"] = req.full_url
        seen["body"] = json.loads(req.data)
        seen["timeout"] = timeout
        return _FakeResponse(_ok_payload())

    item = {"number": 1, "kind": "issue", "title": "t",
            "body_excerpt": "b" * 5000}
    _classifier(opener, timeout=33).classify(item=item, repo_slug="o/r")
    assert seen["url"].startswith("https://api.groq.com/")
    assert seen["timeout"] == 33
    assert seen["body"]["temperature"] == 0
    prompt = seen["body"]["messages"][0]["content"]
    assert "b" * 1200 in prompt
    assert "b" * 1201 not in prompt  # body excerpt is capped


def test_benchmark_metrics_percentile_cost_properties():
    assert benchmark.percentile([], 95) == 0.0
    values = [random.Random(7).random() * 10 for _ in range(50)]
    rng = random.Random(7)
    values = [rng.random() * 10 for _ in range(50)]
    percentiles = [benchmark.percentile(values, p)
                   for p in (0, 25, 50, 75, 95, 100)]
    assert percentiles == sorted(percentiles)
    assert percentiles[-1] == round(max(values), 3)
    empty = benchmark.metrics([])
    assert empty["n"] == 0 and empty["accuracy"] == 0
    assert all(c["precision"] is None and c["recall"] is None
               for c in empty["per_category"].values())
    rows = [{"truth": t, "predicted": p, "seconds": 1.0,
             "prompt_tokens": 100, "completion_tokens": 10}
            for t, p in [("bug", "bug"), ("bug", "docs"),
                         ("docs", "docs"), ("question", "feature")]]
    result = benchmark.metrics(rows)
    assert result["accuracy"] == 0.5
    assert result["per_category"]["bug"]["recall"] == 0.5
    assert result["per_category"]["feature"]["precision"] == 0.0
    assert result["per_category"]["feature"]["recall"] is None
    cost = benchmark.modelled_cost([], 1.0, 2.0)
    assert cost["total_usd"] == 0 and cost["per_issue_usd"] == 0
    cost = benchmark.modelled_cost(rows, 1.0, 2.0)
    assert cost["total_usd"] == pytest.approx(
        (400 / 1e6) + (40 / 1e6 * 2), abs=1e-6)


def test_signal_scores_title_weight_and_version_isolation():
    title_hit = {"title": "documentation", "body_excerpt": ""}
    body_hit = {"title": "x", "body_excerpt": "documentation"}
    assert benchmark.signal_scores(title_hit)["docs"] == \
        2 * benchmark.signal_scores(body_hit)["docs"]
    # V2 feature patterns do not leak into the frozen v1 signals.
    item = {"title": "allow configuring the interval", "body_excerpt": ""}
    assert benchmark.signal_scores(item, "v1")["feature"] == 0
    assert benchmark.signal_scores(item, "v2")["feature"] > 0
    # No signal at all defaults to bug and says so through the scores.
    blank = {"title": "weekly digest", "body_excerpt": "announcement"}
    assert benchmark.signal_category(blank) == "bug"
    assert max(benchmark.signal_scores(blank).values()) == 0
    assert benchmark.heuristic_category(blank) == "bug"


def test_intent_and_symptom_gate_boundaries():
    item = {"title": "Is polling supported?",
            "body_excerpt": "how do I enable it?"}
    # Exact threshold scores fire; one below does not.
    scores = {"question": 3, "docs": 0, "feature": 0, "bug": 0}
    assert benchmark.intent_gate(item, "feature", scores) == \
        "question_intent"
    scores["question"] = 2
    assert benchmark.intent_gate(item, "feature", scores) is None
    scores = {"question": 0, "docs": 3, "feature": 3, "bug": 0}
    assert benchmark.intent_gate(item, "feature", scores) == "docs_remedy"
    scores["feature"] = 4  # feature signals dominate: no docs gate
    assert benchmark.intent_gate(item, "feature", scores) is None
    # Already question: the question gate never re adjudicates.
    scores = {"question": 9, "docs": 0, "feature": 0, "bug": 0}
    assert benchmark.intent_gate(item, "question", scores) is None
    # Symptom gate needs both a symptom title and uncertainty evidence.
    symptom = {"title": "flag not applied",
               "body_excerpt": "expected it to work, is this intended?"}
    assert benchmark.symptom_gate(symptom, "bug") == "symptom_question"
    assert benchmark.symptom_gate(
        {"title": "flag not applied", "body_excerpt": "regression"},
        "bug") is None


# --- Portal: identity restamp, content shapes, retry budgets ---------------

def test_portal_validate_report_restamps_identity_and_labels():
    item = {"number": 7, "kind": "issue", "title": "Real title"}
    report = portal._validate_report({
        "item_number": 999, "item_kind": "pull_request",
        "title": "Lying title", "category": "feature", "priority": "low",
        "summary": "s", "suggested_labels": ["bogus", "bug", "bug"],
        "suggested_next_action": "n"}, item)
    assert (report.item_number, report.item_kind, report.title) == \
        (7, "issue", "Real title")
    assert report.suggested_labels[0] == "enhancement"
    assert "bogus" not in report.suggested_labels
    assert report.suggested_labels.count("bug") == 1
    # Category other has no head label: needs info, never an empty list.
    report = portal._validate_report({
        "category": "other", "priority": "low", "summary": "s",
        "suggested_labels": "not-a-list",
        "suggested_next_action": "n"}, item)
    assert report.suggested_labels
    assert set(report.suggested_labels) <= portal.LABEL_VOCABULARY
    # A drifted category still fails validation outright.
    with pytest.raises(Exception):
        portal._validate_report({
            "category": "enhancement-request", "priority": "low",
            "summary": "s", "suggested_labels": [],
            "suggested_next_action": "n"}, item)


def test_portal_content_of_malformed_payloads():
    assert portal._content_of({}) == ("", None)
    assert portal._content_of({"choices": []}) == ("", None)
    assert portal._content_of({"choices": ["junk"]}) == ("", None)
    assert portal._content_of({"choices": [{"message": "junk"}]})[0] == ""
    content, finish = portal._content_of({"choices": [{
        "message": {"content": [{"text": "a"}, {"text": 3}, "junk",
                                {"text": "b"}]},
        "finish_reason": "stop"}]})
    assert (content, finish) == ("ab", "stop")
    assert portal._content_of({"choices": [{
        "message": {"content": None}, "finish_reason": "length"}]}) == \
        ("", "length")


class _PortalResponse:
    def __init__(self, payload, status=200):
        self._raw = json.dumps(payload).encode()
        self.status = status
        self.headers = {"x-request-id": "req-1"}

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _portal_payload(content):
    return {"id": "cmpl-9", "choices": [{
        "message": {"content": content}, "finish_reason": "stop"}]}


_GOOD = json.dumps({
    "item_number": 1, "item_kind": "issue", "title": "t",
    "category": "docs", "priority": "low", "summary": "s",
    "suggested_labels": ["documentation"], "suggested_next_action": "n"})
_ITEM = {"number": 1, "kind": "issue", "title": "t",
         "body_excerpt": "b", "labels": [], "author": "",
         "created_at": "", "comments": 0}


def test_portal_classify_retry_budgets_and_no_key_leak():
    budgets = []

    def opener(req, timeout=None):
        budgets.append(json.loads(req.data)["max_tokens"])
        assert req.headers["Authorization"] == "Bearer test-key-value"
        if len(budgets) == 1:
            return _PortalResponse(_portal_payload("no json"))
        return _PortalResponse(_portal_payload(_GOOD))

    clf = portal.PortalGemmaClassifier(
        api_key="test-key-value", base_url="https://example.test/",
        opener=opener)
    result = clf.classify(instructions="i", item=_ITEM, repo_slug="o/r")
    assert result.report.category == "docs"
    assert budgets == [512, 1024]  # F21 floor, one raised retry
    assert "test-key-value" not in json.dumps(result.attempts)
    # A validation failure also retries at the raised budget.
    budgets.clear()

    def opener_bad_then_good(req, timeout=None):
        budgets.append(json.loads(req.data)["max_tokens"])
        bad = json.dumps({"category": "nope", "priority": "low",
                          "summary": "s", "suggested_labels": [],
                          "suggested_next_action": "n"})
        return _PortalResponse(
            _portal_payload(bad if len(budgets) == 1 else _GOOD))

    clf = portal.PortalGemmaClassifier(
        api_key="test-key-value", opener=opener_bad_then_good)
    assert clf.classify(instructions="i", item=_ITEM,
                        repo_slug="o/r").report.category == "docs"
    assert budgets == [512, 1024]
    # Transport failure: no retry loop, error carries no key.
    calls = {"n": 0}

    def opener_down(req, timeout=None):
        calls["n"] += 1
        raise urllib.error.URLError("down")

    clf = portal.PortalGemmaClassifier(
        api_key="test-key-value", opener=opener_down)
    with pytest.raises(portal.PortalClassifyError) as excinfo:
        clf.classify(instructions="i", item=_ITEM, repo_slug="o/r")
    assert calls["n"] == 1
    assert "test-key-value" not in str(excinfo.value)
    # A budget already above the retry ceiling is a single attempt.
    budgets.clear()
    clf = portal.PortalGemmaClassifier(
        api_key="test-key-value", max_tokens=2048,
        opener=lambda req, timeout=None: (
            budgets.append(json.loads(req.data)["max_tokens"]),
            _PortalResponse(_portal_payload("no json")))[1])
    with pytest.raises(portal.PortalClassifyError):
        clf.classify(instructions="i", item=_ITEM, repo_slug="o/r")
    assert budgets == [2048]
    # Missing key refuses before any request.
    clf = portal.PortalGemmaClassifier(api_key="  ", opener=opener_down)
    with pytest.raises(portal.PortalClassifyError, match="not set"):
        clf.classify(instructions="i", item=_ITEM, repo_slug="o/r")
    assert portal.portal_key_present({"CORTENSOR_API_KEY": "  "}) is False
    assert portal.portal_key_present({"CORTENSOR_API_KEY": " k "}) is True


# --- Relay: pacer garbage headers, credential route, traversal -------------

def test_pacer_observe_garbage_headers_never_raises():
    pacer = relay.GroqPacer()
    pacer.tokens = 1000.0
    for headers in [
            {"x-ratelimit-remaining-tokens": "abc"},
            {"x-ratelimit-remaining-tokens": "12.5",
             "x-ratelimit-limit-tokens": "lots"},
            {"x-ratelimit-remaining-tokens": "-50"},
            {}, None, object()]:
        seen = pacer.observe(headers)
        assert isinstance(seen, dict)
    assert pacer.tokens >= 0
    # A valid header still resyncs down after garbage ones.
    seen = pacer.observe({"x-ratelimit-remaining-tokens": "250"})
    assert seen["rl_remaining_tokens"] == 250
    assert pacer.tokens <= 250


def test_pacer_retry_delay_garbage_falls_through_headers():
    pacer = relay.GroqPacer()
    # Garbage Retry-After falls to the reset header, not straight to
    # backoff.
    assert pacer.retry_delay(
        {"Retry-After": "soon", "x-ratelimit-reset-tokens": "30s"},
        attempt=0) == 30.5
    assert pacer.retry_delay({"Retry-After": "soon"}, attempt=0) == 5.5
    assert pacer.retry_delay(
        {"x-ratelimit-reset-tokens": "garbage"}, attempt=1) == 10.5
    assert pacer.retry_delay(None, attempt=0) == 5.5


def test_pacer_estimate_charge_token_field_variants():
    reserve = relay.GroqPacer.DEFAULT_COMPLETION_RESERVE
    for payload, expected_completion in [
            ({"max_tokens": 100}, 100),
            ({"max_completion_tokens": 200, "max_tokens": 100}, 200),
            ({"max_tokens": 0}, reserve),
            ({"max_tokens": -5}, reserve),
            ({"max_tokens": "100"}, reserve),
            ({"max_tokens": None}, reserve),
            ({}, reserve)]:
        body = json.dumps(payload).encode()
        charge = relay.GroqPacer.estimate_charge(body)
        assert charge == max(1, len(body) // 4) + expected_completion, \
            payload
    assert relay.GroqPacer.estimate_charge(b"") >= reserve
    assert relay.GroqPacer.estimate_charge(b"\xff\xfe") >= reserve


def test_relay_credential_route_precedence(monkeypatch):
    class Req:
        def __init__(self):
            self.headers = {}

        def add_header(self, key, value):
            self.headers[key] = value

    monkeypatch.setenv("GROQ_API_KEY", " env-key-value ")
    req = Req()
    assert relay.attach_credential(
        req, "custom.groq", ["api.groq.com"], "GROQ_API_KEY") == \
        "environment"
    assert req.headers["Authorization"] == "Bearer env-key-value"
    # No env key: the surrogate route is used with its allowed hosts.
    monkeypatch.delenv("GROQ_API_KEY")
    seen = {}
    monkeypatch.setattr(
        relay, "add_surrogate_to_request",
        lambda req, name, allowed_hosts=None: seen.update(
            name=name, hosts=allowed_hosts))
    assert relay.attach_credential(
        Req(), "custom.groq", ["api.groq.com"], "GROQ_API_KEY") == \
        "surrogate"
    assert seen == {"name": "custom.groq", "hosts": ["api.groq.com"]}
    # Neither route: a stated error naming the variable, no silent send.
    monkeypatch.setattr(relay, "add_surrogate_to_request", None)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        relay.attach_credential(
            Req(), "custom.groq", ["api.groq.com"], "GROQ_API_KEY")
    # Every provider's allowed host is its upstream host.
    for base, _, hosts, _ in relay.PROVIDERS.values():
        assert hosts == [base.split("/")[2]]


def test_relay_handler_rejects_traversal_and_non_v1(tmp_path, monkeypatch):
    forwarded = []
    credential_calls = []

    class FakeOpener:
        def open(self, request, timeout=600):
            forwarded.append(request.full_url)
            return _PortalResponse({"ok": True})

    monkeypatch.setattr(relay, "_OPENER", FakeOpener())
    monkeypatch.setattr(
        relay, "attach_credential",
        lambda *a, **k: credential_calls.append(a) or "environment")
    state = relay.RelayState(tmp_path / "relay.log", provider="gemini")
    server = ThreadingHTTPServer(("127.0.0.1", 0), relay.make_handler(state))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        def post(path):
            req = urllib.request.Request(
                base + path, data=b'{"model":"m"}', method="POST",
                headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as res:
                    return res.status
            except urllib.error.HTTPError as exc:
                exc.read()
                return exc.code

        assert post("/v1/chat/completions") == 200
        assert forwarded == [
            "https://generativelanguage.googleapis.com"
            "/v1beta/openai/chat/completions"]
        # Traversal out of /v1 is refused before any credential attaches.
        for path in ["/v1/../models", "/v1/chat/../../models",
                     "/v1/%2e%2e/models", "/admin", "/v2/chat"]:
            assert post(path) == 404, path
        assert len(forwarded) == 1
        assert len(credential_calls) == 1
        with urllib.request.urlopen(base + "/health", timeout=5) as res:
            assert json.loads(res.read()) == {"ok": True}
    finally:
        server.shutdown()


def test_relay_error_summary_truncation_caps():
    payload = json.dumps({"error": {
        "code": "c" * 500, "message": "m" * 5000,
        "failed_generation": "secret model output"}}).encode()
    summary = relay._error_summary(payload)
    assert len(summary["error_code"]) == 80
    assert len(summary["error_message"]) == 300
    assert "secret" not in json.dumps(summary)
    assert relay._error_summary(b'{"error": "plain string"}') == \
        {"error_message": "plain string"}
    assert relay._model_of(b"not json") == ""
    assert relay._model_of(b'{"model": 42}') == "42"


# --- Triage salvage, memory census, tools -----------------------------------

def test_salvage_property_random_nested_objects_in_prose():
    rng = random.Random(20261218)

    def random_value(depth=0):
        choices = ["int", "str", "bool", "none"]
        if depth < 3:
            choices += ["list", "dict"]
        kind = rng.choice(choices)
        if kind == "int":
            return rng.randint(-1000, 1000)
        if kind == "str":
            return rng.choice(
                ["plain", "with {braces}", 'quote "inside"',
                 "back\\slash", "unicode é", ""])
        if kind == "bool":
            return rng.choice([True, False])
        if kind == "none":
            return None
        if kind == "list":
            return [random_value(depth + 1) for _ in range(rng.randint(0, 3))]
        return {f"k{i}": random_value(depth + 1)
                for i in range(rng.randint(0, 3))}

    for _ in range(200):
        obj = {"a": random_value(), "b": random_value()}
        text = f"prose before {json.dumps(obj)} prose after"
        assert triage._extract_json_object(text) == obj
    # The first parseable object wins; later objects are ignored.
    assert triage._extract_json_object('{"a": 1} {"b": 2}') == {"a": 1}
    # Escaped backslash before a quote does not end the string early.
    text = '{"path": "c:\\\\", "n": 1}'
    assert triage._extract_json_object(text) == {"path": "c:\\", "n": 1}


def test_memory_census_malformed_rows_and_other_repos(tmp_path):
    import sqlite3

    db_dir = tmp_path / ".openminion" / "memory"
    db_dir.mkdir(parents=True)
    con = sqlite3.connect(db_dir / "memory.db")
    con.execute(
        "CREATE TABLE memory_records "
        "(key TEXT, content_json TEXT, is_deleted INTEGER)")
    con.executemany("INSERT INTO memory_records VALUES (?, ?, ?)", [
        ("fact:triaged_o_r_5", json.dumps("Triaged o/r issue #5"), 0),
        ("fact:triaged_o_r_6", "not json at all", 0),
        ("fact:other", json.dumps("Triaged other/repo issue #7"), 0),
        ("fact:other2", json.dumps({"nested": "Triaged o/r issue #8"}), 0),
        (None, None, 0),
        ("fact:triaged_o_r_9", json.dumps("Triaged o/r issue #9"), 1),
    ])
    con.commit()
    con.close()
    numbers = triage._memory_triaged_numbers(tmp_path, "o", "r")
    assert 5 in numbers
    assert 7 not in numbers   # another repo's record
    assert 9 not in numbers   # soft deleted
    # A corrupt store file raises rather than reporting everything new:
    # silently re-triaging is worse than a stated failure. (Characterised
    # so a future change to swallow it is a deliberate decision.)
    (db_dir / "memory.db").write_bytes(b"not a database")
    with pytest.raises(Exception):
        triage._memory_triaged_numbers(tmp_path, "o", "r")


def test_tools_comment_path_and_fetch_isolation(monkeypatch):
    calls = []
    monkeypatch.setattr(
        tools.github_api, "add_comment",
        lambda o, r, n, body: calls.append((o, r, n, body))
        or {"html_url": "https://example/c/1"})
    tools.configure("owner", "repo")
    out = tools.propose_github_write(7, "post_comment", comment="hello")
    assert out == "posted comment on owner/repo#7: https://example/c/1"
    assert calls == [("owner", "repo", 7, "hello")]
    # Action names are exact: case variants reach nothing.
    assert tools.propose_github_write(7, "Add_Label", label="bug") \
        .startswith("error")
    assert tools.propose_github_write(7, "add_label ", label="bug") \
        .startswith("error")
    # last_fetch returns a copy: mutating it cannot poison the cache.
    items = [{"number": 1, "kind": "issue", "title": "t", "labels": [],
              "author": "a", "created_at": "", "comments": 0,
              "body_excerpt": "b"}]
    monkeypatch.setattr(
        tools.github_api, "list_open_items",
        lambda o, r, limit=25: items)
    tools.fetch_open_items(limit=5)
    snapshot = tools.last_fetch()
    snapshot.append({"number": 999})
    assert [i["number"] for i in tools.last_fetch()] == [1]
