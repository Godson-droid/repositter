"""Hosted classify/quorum/chat service guards.

No network beyond loopback, no provider key, no GitHub write. Covers the
deployable judge path: labelled demo mode with no key, exact CORS
allowlist, body caps and validation, rate and concurrency limits,
provider fallback with sanitized errors, same origin dashboard serving,
and the Docker/Render/dashboard config contract.
"""

import json
import threading
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from repositter import endpoint
from repositter.benchmark import ClassifyOutcome
from repositter.endpoint import (
    EndpointConfig,
    EndpointError,
    RateLimiter,
    classify_item,
    health_payload,
    hosted_chat,
    quorum_item,
    scrub_secrets,
)
from repositter.quorum import RouterVote, env_routers
from repositter.schemas import TriageReport

ROOT = Path(__file__).resolve().parents[1]
ITEM = {"number": 7, "kind": "issue", "title": "Docs: enable polling",
        "body_excerpt": "documentation example needed"}


def demo_config(**overrides):
    return EndpointConfig(env={}, static_dir=None, **overrides)


@contextmanager
def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def request(base, path, method="GET", payload=None, headers=None, raw=None):
    data = raw
    if payload is not None:
        data = json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=data, method=method)
    if payload is not None:
        req.add_header("Content-Type", "application/json")
    for name, value in (headers or {}).items():
        req.add_header(name, value)
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, res.headers, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


def as_json(body):
    return json.loads(body or b"{}")


def report(category="bug"):
    return TriageReport(
        item_number=7, item_kind="issue", title=ITEM["title"],
        category=category, priority="high", summary="s",
        suggested_labels=["bug"], suggested_next_action="hold")


# --- configuration, scrubbing, rate limiter ------------------------------

def test_config_from_env_providers_origins_and_clamps():
    config = EndpointConfig.from_env({
        "GROQ_API_KEY": "x", "CORTENSOR_API_KEY": " ",
        "REPOSSITTER_CORS_ORIGINS": "https://example.com/",
        "REPOSSITTER_MAX_BODY_BYTES": "999999999",
        "REPOSSITTER_RATE_LIMIT_PER_MINUTE": "not-a-number",
        "REPOSSITTER_ALLOW_LOCALHOST_ORIGINS": "false",
    })
    assert config.providers_configured()["groq"] is True
    assert config.providers_configured()["portal-gemma"] is False
    # An explicit allowlist replaces the default; unset keeps the
    # dashboard origin.
    assert config.cors_origins == ("https://example.com",)
    assert EndpointConfig.from_env({}).cors_origins == \
        ("https://godson-droid.github.io",)
    assert 1024 <= config.max_body_bytes <= 1048576  # clamped
    assert config.rate_limit_per_minute in (12, 20)  # default kept
    assert config.allow_localhost_origins is False
    # Legacy REPOSITTER_ spelling still resolves.
    legacy = EndpointConfig.from_env({"REPOSITTER_TRUST_PROXY": "1"})
    assert legacy.trust_proxy is True


def test_hosted_deadlines_cover_recorded_portal_latency():
    # Portal legs took 17 to 64 seconds, but serial retry plus
    # fallback exceeded judge patience. Hedge instead, cap at 90.
    config = EndpointConfig.from_env({
        "REPOSSITTER_CLASSIFY_DEADLINE_SECONDS": "150",
        "REPOSSITTER_QUORUM_DEADLINE_SECONDS": "120",
        "REPOSSITTER_CHAT_DEADLINE_SECONDS": "120"})
    assert config.provider_timeout_seconds == 75
    assert config.classify_deadline_seconds == 90
    assert config.quorum_deadline_seconds == 90
    assert config.chat_deadline_seconds == 90
    assert config.classify_hedge_delay_seconds == 20
    clf = endpoint._provider_classifier("portal-gemma", 90)
    assert clf.timeout_seconds == 75
    assert clf.deadline_seconds == 90
    assert clf.max_tokens == 512
    render = (ROOT / "render.yaml").read_text()
    for needle in ('REPOSSITTER_PROVIDER_TIMEOUT_SECONDS',
                   'REPOSSITTER_CLASSIFY_DEADLINE_SECONDS',
                   'REPOSSITTER_QUORUM_DEADLINE_SECONDS',
                   'REPOSSITTER_CHAT_DEADLINE_SECONDS',
                   'REPOSSITTER_CLASSIFY_HEDGE_DELAY_SECONDS'):
        assert needle in render


def test_scrub_removes_env_keys_and_bearer_tokens():
    env = {"GROQ_API_KEY": "gsk-secret-value-123456"}
    out = scrub_secrets(
        {"error": "failed gsk-secret-value-123456 Bearer abcdefgh12345678"},
        env)
    assert "gsk-secret" not in out["error"]
    assert "abcdefgh12345678" not in out["error"]
    assert "[redacted]" in out["error"]


def test_rate_limiter_blocks_after_limit():
    limiter = RateLimiter()
    assert limiter.check("model", "1.2.3.4", 2) is None
    assert limiter.check("model", "1.2.3.4", 2) is None
    retry = limiter.check("model", "1.2.3.4", 2)
    assert retry is not None and retry > 0
    assert limiter.check("model", "5.6.7.8", 2) is None


# --- health and CORS -------------------------------------------------------

def test_health_demo_mode_labelled_and_keyless():
    payload = health_payload(demo_config())
    assert payload["ok"] and payload["mode"] == "demo"
    assert payload["live"] is False and payload["primary_route"] is None
    assert payload["keys_in_browser"] is False
    assert not any(payload["providers_configured"].values())
    with serve(endpoint.make_handler(config=demo_config())) as base:
        status, headers, body = request(base, "/health?probe=1")
        assert status == 200 and as_json(body)["mode"] == "demo"
        assert headers["Cache-Control"] == "no-store"
        assert headers["X-Request-Id"]
        status, _, body = request(base, "/health", method="HEAD")
        assert status == 200 and body == b""


def test_health_live_reports_presence_only_never_the_key():
    config = EndpointConfig(
        env={"GROQ_API_KEY": "gsk-secret-value-123456"}, static_dir=None)
    with serve(endpoint.make_handler(config=config)) as base:
        status, _, body = request(base, "/health")
        payload = as_json(body)
        assert status == 200 and payload["mode"] == "live"
        assert payload["primary_route"] == "groq"
        assert payload["providers_configured"]["groq"] is True
        assert b"gsk-secret" not in body


def test_cors_exact_allowlist_not_prefix():
    with serve(endpoint.make_handler(config=demo_config())) as base:
        _, headers, _ = request(
            base, "/health",
            headers={"Origin": "https://godson-droid.github.io"})
        assert headers["Access-Control-Allow-Origin"] == \
            "https://godson-droid.github.io"
        for origin in ("https://evil.example",
                       "http://localhost.evil.example",
                       "http://127.0.0.1.evil.example",
                       "https://godson-droid.github.io.evil.example"):
            _, headers, _ = request(base, "/health",
                                    headers={"Origin": origin})
            assert headers.get("Access-Control-Allow-Origin") is None
            status, _, _ = request(base, "/classify", method="OPTIONS",
                                   headers={"Origin": origin})
            assert status == 403
        status, headers, body = request(
            base, "/classify", method="OPTIONS",
            headers={"Origin": "http://localhost:5173"})
        assert status == 204 and body == b""
        assert headers["Access-Control-Allow-Origin"] == \
            "http://localhost:5173"


def test_unknown_route_and_wrong_method_are_json_errors():
    with serve(endpoint.make_handler(config=demo_config())) as base:
        status, _, body = request(base, "/nope")
        assert status == 404 and as_json(body)["error"] == "not_found"
        status, _, body = request(base, "/classify")
        assert status == 405
        assert as_json(body)["error"] == "method_not_allowed"


def test_dashboard_served_same_origin_with_traversal_guard(tmp_path):
    (tmp_path / "index.html").write_text("<h1>RepoSitter</h1>")
    (tmp_path / "app.js").write_text("console.log(1)")
    config = EndpointConfig(env={}, static_dir=tmp_path)
    with serve(endpoint.make_handler(config=config)) as base:
        status, headers, body = request(base, "/")
        assert status == 200 and b"RepoSitter" in body
        assert "Content-Security-Policy" in headers
        status, _, _ = request(base, "/../endpoint.py")
        assert status in (200, 404)  # SPA fallback or 404, never the file
        _, _, body = request(base, "/%2e%2e/%2e%2e/repositter/endpoint.py")
        assert b"EndpointConfig" not in body


# --- demo mode: classify, quorum, chat -----------------------------------

def test_demo_classify_quorum_chat_labelled_no_model_call():
    with serve(endpoint.make_handler(config=demo_config())) as base:
        status, _, body = request(base, "/classify", method="POST", payload={
            "repo": "o/r", "number": 7, "kind": "issue",
            "title": "Docs: enable polling",
            "body": "documentation example needed"})
        payload = as_json(body)
        assert status == 200 and payload["demo"] is True
        assert payload["live"] is False
        assert payload["route"] == "demo-heuristic"
        assert payload["report"]["category"] == "docs"

        status, _, body = request(base, "/quorum", method="POST", payload={
            "repo": "o/r", "number": 7, "title": "Crash on startup",
            "body": "traceback exception"})
        payload = as_json(body)
        assert status == 200 and payload["demo"] is True
        assert payload["agreement"] == "single"
        assert [v["router"] for v in payload["votes"]] == ["demo-heuristic"]
        assert payload["dissent"] == []
        assert "no provider key" in payload["notice"].lower()

        status, _, body = request(base, "/chat", method="POST", payload={
            "message": "classify: Docs: polling\nexample needed",
            "history": []})
        payload = as_json(body)
        assert status == 200 and payload["intent"] == "classify"
        assert payload["demo"] is True and payload["mode"] == "demo"
        assert payload["reply"].startswith("[Demo mode, heuristic only]")

        # Grounded facts still answer with no key at all.
        status, _, body = request(base, "/chat", method="POST", payload={
            "message": "benchmark accuracy?", "history": []})
        payload = as_json(body)
        assert status == 200 and payload["intent"] == "benchmark"
        assert payload["grounding"]


def test_demo_fallback_disabled_is_503_not_a_fake_verdict():
    with pytest.raises(EndpointError) as caught:
        classify_item(ITEM, "o/r", env={}, demo_fallback=False)
    assert caught.value.status == 503
    with pytest.raises(EndpointError) as caught:
        quorum_item(ITEM, "o/r", env={}, demo_fallback=False)
    assert caught.value.status == 503


# --- request guards --------------------------------------------------------

def test_body_cap_content_type_and_json_guards():
    config = demo_config(max_body_bytes=1024)
    with serve(endpoint.make_handler(config=config)) as base:
        status, _, body = request(
            base, "/classify", method="POST", raw=b"x" * 2048,
            headers={"Content-Type": "application/json"})
        assert status == 413 and as_json(body)["error"] == "body_too_large"
        status, _, body = request(
            base, "/classify", method="POST", raw=b"{}",
            headers={"Content-Type": "text/plain"})
        assert status == 415
        assert as_json(body)["error"] == "unsupported_media_type"
        status, _, body = request(
            base, "/classify", method="POST", raw=b"not json",
            headers={"Content-Type": "application/json"})
        assert status == 400 and as_json(body)["error"] == "invalid_json"
        status, _, body = request(base, "/classify", method="POST",
                                  payload=["not", "an", "object"])
        assert status == 400


@pytest.mark.parametrize("payload", [
    {"title": ""},
    {"title": "t", "kind": "banana"},
    {"title": "t", "number": -1},
    {"title": "t", "number": True},
    {"title": "t", "number": "seven"},
])
def test_classify_field_validation(payload):
    with serve(endpoint.make_handler(config=demo_config())) as base:
        status, _, body = request(base, "/classify", method="POST",
                                  payload=payload)
        assert status == 400 and as_json(body)["ok"] is False


@pytest.mark.parametrize("payload", [
    {"message": ""},
    {"message": "hi", "history": "nope"},
])
def test_chat_field_validation(payload):
    with serve(endpoint.make_handler(config=demo_config())) as base:
        status, _, body = request(base, "/chat", method="POST",
                                  payload=payload)
        assert status == 400 and as_json(body)["ok"] is False


def test_rate_limit_returns_429_with_retry_after():
    config = demo_config(rate_limit_per_minute=2)
    payload = {"title": "Docs: polling", "body": "example"}
    with serve(endpoint.make_handler(config=config)) as base:
        assert request(base, "/classify", method="POST",
                       payload=payload)[0] == 200
        assert request(base, "/classify", method="POST",
                       payload=payload)[0] == 200
        status, headers, body = request(base, "/classify", method="POST",
                                        payload=payload)
        assert status == 429 and int(headers["Retry-After"]) > 0
        assert as_json(body)["error"] == "rate_limited"
        assert request(base, "/health")[0] == 200


def test_concurrency_cap_returns_503_while_busy():
    entered = threading.Event()
    release = threading.Event()

    def slow(item, repo="o/r"):
        entered.set()
        release.wait(timeout=10)
        return {"ok": True}

    config = demo_config(max_concurrent=1)
    handler = endpoint.make_handler(classify_fn=slow, config=config)
    with serve(handler) as base:
        first = threading.Thread(
            target=lambda: request(base, "/classify", method="POST",
                                   payload={"title": "t"}),
            daemon=True)
        first.start()
        assert entered.wait(timeout=5)
        try:
            status, headers, body = request(
                base, "/classify", method="POST", payload={"title": "t"})
            assert status == 503 and headers["Retry-After"]
            assert as_json(body)["error"] == "busy"
        finally:
            release.set()
            first.join(timeout=5)


# --- live routes: fallback, failure honesty, quorum membership -----------

class _FakeGroq:
    def classify(self, *, item, repo_slug):
        return ClassifyOutcome(
            report=report(), seconds=0.1, prompt_tokens=10,
            completion_tokens=5, model="fake-groq")


class _FailingPortal:
    def classify(self, *, instructions, item, repo_slug):
        raise RuntimeError("portal capacity Bearer abcdefgh12345678")


def test_classify_falls_back_from_portal_and_scrubs_error():
    out = classify_item(ITEM, "o/r", portal=_FailingPortal(),
                        groq=_FakeGroq(), env={})
    assert out["ok"] and out["route"] == "groq" and out["live"] is True
    assert out["fallback_used"] is True
    assert out["route_attempts"][0]["route"] == "portal-gemma"
    assert out["route_attempts"][0]["ok"] is False
    assert "abcdefgh12345678" not in json.dumps(out)


def test_classify_hedges_fallback_while_portal_pending():
    import time as _time
    class _SlowPortal:
        def classify(self, *, instructions, item, repo_slug):
            _time.sleep(0.4)
            raise RuntimeError("portal late failure")
    started = _time.time()
    out = classify_item(ITEM, "o/r", portal=_SlowPortal(),
                        groq=_FakeGroq(), env={}, deadline_seconds=2,
                        hedge_delay_seconds=0.05)
    assert _time.time() - started < 0.3
    assert out["route"] == "groq" and out["winner_route"] == "groq"
    assert out["fallback_used"] is True and out["hedged"] is True
    portal_attempt = out["route_attempts"][0]
    assert portal_attempt["ok"] is False
    assert portal_attempt["hedged_out"] is True
    assert "not counted as success or dissent" in portal_attempt["error"]


def test_classify_portal_fast_win_does_not_start_fallback():
    from repositter.portal import PortalResult
    class _FastPortal:
        def classify(self, *, instructions, item, repo_slug):
            return PortalResult(report=report(), model="gemma4",
                completion_id="chatcmpl-test", attempts=[{"status": 200}])
    out = classify_item(ITEM, "o/r", portal=_FastPortal(),
                        groq=_FakeGroq(), env={}, deadline_seconds=2,
                        hedge_delay_seconds=1)
    assert out["route"] == "portal-gemma"
    assert out["fallback_used"] is False
    assert out["route_attempts"][0]["completion_id"] == "chatcmpl-test"
    assert "not started" in out["route_attempts"][1]["error"]


def test_classify_all_routes_fail_is_error_never_demo_substitute():
    class _FailingGroq:
        def classify(self, *, item, repo_slug):
            raise RuntimeError("HTTP 503 capacity")

    # A configured provider failing is reported as a failure with the
    # attempts preserved; demo is only for no key / forced demo mode.
    with pytest.raises(EndpointError) as caught:
        classify_item(ITEM, "o/r", env={},
                      providers=[("groq", _FailingGroq())])
    assert caught.value.status in (502, 504)
    detail = caught.value.detail
    attempts = detail.get("route_attempts") or detail.get("attempted_routes")
    assert attempts and attempts[0]["route"] == "groq"


def test_env_routers_only_include_keyed_providers():
    assert [name for name, _ in env_routers(env={})] == []
    assert [name for name, _ in env_routers(
        env={"GEMINI_API_KEY": "x"})] == ["gemini"]
    assert [name for name, _ in env_routers(env={
        "CORTENSOR_API_KEY": "x", "GEMINI_API_KEY": "y",
        "GROQ_API_KEY": "z"})] == ["portal-gemma", "gemini", "groq"]
    assert [name for name, _ in env_routers(providers=("groq",))] == ["groq"]


def test_quorum_preserves_failed_vote_and_all_fail_carries_votes():
    def vote(router, category, ok=True):
        return RouterVote(router=router, model="m", ok=ok,
                          category=category, priority="high", seconds=0.01,
                          error=None if ok else "HTTP 503",
                          report=report(category or "bug").model_dump())

    routers = [("gemini", lambda i, s: vote("gemini", None, ok=False)),
               ("groq", lambda i, s: vote("groq", "bug"))]
    out = quorum_item(ITEM, "o/r", routers=routers, env={})
    assert out["live"] is True and out["consensus_category"] == "bug"
    assert out["agreement"] == "single"
    assert [v["ok"] for v in out["votes"]] == [False, True]

    failing = [("groq", lambda i, s: vote("groq", None, ok=False))]
    with pytest.raises(EndpointError) as caught:
        quorum_item(ITEM, "o/r", routers=failing, env={})
    assert caught.value.status == 502
    assert caught.value.detail["votes"][0]["error"] == "HTTP 503"


def test_hosted_chat_live_mode_when_router_key_present():
    config = EndpointConfig(env={"GROQ_API_KEY": "x"}, static_dir=None)
    out = hosted_chat("benchmark accuracy?", config=config)
    assert out["intent"] == "benchmark" and out["mode"] == "live"
    assert out["demo"] is False and "notice" not in out


# --- deploy and dashboard config contract --------------------------------

def test_deploy_files_ship_no_key_and_no_broad_copy():
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "USER repositter" in dockerfile
    assert "requirements-hosted.txt" in dockerfile
    # web/dist is not committed: the dashboard is built from committed
    # source in a Node stage and copied into the Python runtime, so a
    # clean checkout builds with no local prebuild.
    assert "FROM node:" in dockerfile and "AS web-build" in dockerfile
    assert "npm ci" in dockerfile and "vite build" in dockerfile
    assert "COPY --from=web-build /build/web/dist/ ./web/dist/" in dockerfile
    assert "COPY . " not in dockerfile and "COPY ./" not in dockerfile
    assert "HEALTHCHECK" in dockerfile and "/health" in dockerfile
    dockerignore = (ROOT / ".dockerignore").read_text()
    assert "\n*\n" in dockerignore and "**/.env*" in dockerignore
    assert "!web/**" in dockerignore
    assert "web/node_modules/**" in dockerignore
    assert "web/dist/**" in dockerignore
    render = (ROOT / "render.yaml").read_text()
    assert "healthCheckPath: /health" in render
    assert render.count("sync: false") == 4
    for name in ("CORTENSOR_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY",
                 "OPENROUTER_API_KEY"):
        assert name in render
    assert "https://godson-droid.github.io" in render
    hosted = (ROOT / "requirements-hosted.txt").read_text()
    assert "pydantic==" in hosted and "openminion" not in hosted


def test_dashboard_endpoint_config_is_opt_in_and_keyless():
    lib = (ROOT / "web/src/lib/liveEndpoint.ts").read_text()
    assert "VITE_REPOSITTER_ENDPOINT" in lib
    assert "resolveLiveEndpoint" in lib
    assert "checkHealth" in lib
    example = (ROOT / "web/.env.example").read_text()
    assert "VITE_REPOSITTER_ENDPOINT" in example
    assert "API_KEY" not in example
    classify = (ROOT / "web/src/components/InteractiveClassify.tsx").read_text()
    assert "liveEndpoint" in classify
    assert "replay" in classify.lower()  # recorded replay remains
    chat = (ROOT / "web/src/components/QuorumChat.tsx").read_text()
    assert "liveEndpoint" in chat


def test_closed_loop_demo_shows_full_moat_flow():
    from repositter.endpoint import closed_loop_item
    out = closed_loop_item(
        {"number": 0, "kind": "issue",
         "title": "Docs: add polling example for webhook retries",
         "body_excerpt": "documentation example and support for retries"},
        "openminion/openminion", config=EndpointConfig(env={}))
    steps = [s["step"] for s in out["steps"]]
    assert steps == [
        "repo label semantics profile",
        "taxonomy and secondary category",
        "quorum dissent deadline",
        "approval gate",
        "correction learning updates profile",
        "chat memory",
        "verifier hashes",
    ]
    assert out["demo"] is True and out["live"] is False
    assert out["gate"]["held"] is True
    assert out["gate"]["github_write_calls"] == 0
    assert out["gate"]["chat_can_execute_write"] is False
    correction = out["steps"][4]
    assert correction["profile_after"]["n"] == \
        correction["profile_before"]["n"] + 1
    assert correction["profile_after"]["corrections_applied"] == 1
    assert len(out["hashes"]["closed_loop_core_sha256"]) == 64
    assert len(out["rival_gaps"]) == 7
    assert out["steps"][5]["turns"][1]["intent"] == "correction"


def test_closed_loop_route_over_http():
    handler = endpoint.make_handler(config=EndpointConfig(env={}))
    with serve(handler) as base:
        status, _, body = request(
            base, "/demo/closed-loop", method="POST",
            payload={"repo": "o/r", "title": "Crash on startup",
                     "body": "traceback exception",
                     "correction_category": "question"})
        payload = as_json(body)
        assert status == 200 and payload["ok"] is True
        assert payload["steps"][4]["correction"]["to_category"] == "question"


def test_classify_hanging_providers_return_by_deadline():
    # Scaled version of the 90s ceiling / 91s hard wall: both
    # providers hang far past deadline, hedge starts fallback, and
    # classify still returns a 502 with attempts by the deadline.
    import time as _time

    class _HangingPortal:
        def classify(self, *, instructions, item, repo_slug):
            _time.sleep(5)

    class _HangingGroq:
        def classify(self, *, item, repo_slug):
            _time.sleep(5)

    started = _time.monotonic()
    with pytest.raises(EndpointError) as caught:
        classify_item(ITEM, "o/r", portal=_HangingPortal(),
                      groq=_HangingGroq(), env={},
                      deadline_seconds=0.6, hedge_delay_seconds=0.05)
    elapsed = _time.monotonic() - started
    assert elapsed < 1.1
    assert caught.value.status == 502
    attempts = caught.value.detail["route_attempts"]
    assert [a["route"] for a in attempts] == ["portal-gemma", "groq"]
    assert all("deadline exceeded" in a["error"] for a in attempts)
    assert all(a["hedged_out"] is True for a in attempts)


def test_quorum_hanging_routers_return_by_deadline():
    import time as _time
    from repositter.quorum import NoRouterAnswered, quorum_classify

    def hang(item, slug):
        _time.sleep(5)

    started = _time.monotonic()
    with pytest.raises(NoRouterAnswered) as caught:
        quorum_classify(
            ITEM, "o/r",
            routers=[("portal-gemma", hang), ("gemini", hang)],
            deadline_seconds=0.4)
    assert _time.monotonic() - started < 0.9
    assert len(caught.value.votes) == 2
    assert all("deadline exceeded" in v.error
               for v in caught.value.votes)


def test_handler_hard_deadline_releases_concurrency_slot():
    # One slot only. First classify hangs past the hard wall and
    # must 504; the abandoned daemon must not keep the slot, so a
    # second classify succeeds immediately after.
    import time as _time
    calls = {"n": 0}

    def classify_fn(item, repo):
        calls["n"] += 1
        if calls["n"] == 1:
            _time.sleep(5)
        return {"ok": True, "route": "fake", "report": report().model_dump()}

    config = demo_config(max_concurrent=1,
                         classify_deadline_seconds=0.2)
    handler = endpoint.make_handler(
        classify_fn=classify_fn, config=config)
    with serve(handler) as base:
        started = _time.monotonic()
        status, _headers, body = request(
            base, "/classify", method="POST",
            payload={"title": "Crash on startup"})
        elapsed = _time.monotonic() - started
        assert status == 504
        assert elapsed < 1.7  # 0.2 deadline + 1s grace, scaled 91s
        assert as_json(body)["error"] == "deadline_exceeded"
        status, _headers, body = request(
            base, "/classify", method="POST",
            payload={"title": "Crash on startup"})
        assert status == 200 and as_json(body)["ok"] is True
