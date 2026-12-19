"""Hosted live judge endpoint: classify, quorum, chat, health, dashboard.

One stdlib-only process is the whole hosted judge path. It serves the
built dashboard (``web/dist``) and the JSON API from the same origin, so
a judge opens one URL, sees live status, and classifies a real or pasted
issue without installing anything and without any key in the browser.

Route order for ``POST /classify`` is Portal Gemma first (when
``CORTENSOR_API_KEY`` is set in the server environment), then Gemini,
Groq and OpenRouter for whichever keys the server holds. Classify is
hedged: Portal starts first, the next provider starts after a short
hedge delay or immediately on Portal failure, and the first success
wins inside a 90 second ceiling. Failed and still pending attempts are
recorded, so a Gemini win is never presented as Portal success. ``POST /quorum`` votes the configured routers
concurrently under a deadline. ``POST /chat`` answers grounded
maintainer questions and classifies through the same hosted quorum;
it never executes a GitHub write.

Hosted hardening, all bounded and stated in ``GET /health``: per client
rate limits, a global model request cap, a concurrency cap, request
body and field size limits, per route deadlines, an explicit CORS
allowlist, security headers, request ids, and secret scrubbing of every
response. Keys are read from the server environment only. A provider
whose key is absent is never called, so the author machine credential
surrogate can never be used by a hosted deployment.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import mimetypes
import os
import queue
import re
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .benchmark import GroqClassifier, INSTRUCTIONS, signal_category, signal_scores
from .chat import chat_reply
from .portal import PortalGemmaClassifier, RETRY_MAX_TOKENS, portal_key_present
from .quorum import env_routers, quorum_classify

ROOT = Path(__file__).resolve().parents[1]
SERVICE = "repositter-live"
VERSION = "1.0.0"

PROVIDER_ENV = {
    "portal-gemma": "CORTENSOR_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}
PROVIDER_MODELS = {
    "portal-gemma": "gemma4",
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-120b",
    "openrouter": "cohere/north-mini-code:free",
}
CLASSIFY_ORDER = ["portal-gemma", "gemini", "groq", "openrouter"]
QUORUM_ORDER = ["portal-gemma", "gemini", "groq"]
DEFAULT_CORS_ORIGINS = ("https://godson-droid.github.io",)
API_ROUTES = ("/classify", "/quorum", "/chat", "/demo/closed-loop")
SECRET_ENV_NAMES = tuple(PROVIDER_ENV.values())
# Portal capacity is the scarce resource. One in flight Portal classify
# per process prevents judge clicks from competing with each other for
# the same gateway capacity; queued callers get a bounded wait and the
# wait is recorded in the attempt ledger.
_PORTAL_CLASSIFY_SEMAPHORE = threading.BoundedSemaphore(1)
_PORTAL_EVIDENCE_LOCK = threading.Lock()
_PORTAL_EVIDENCE = []
_PORTAL_IN_FLIGHT = 0


class EndpointError(RuntimeError):
    """An error with an HTTP status and a stable machine readable code."""

    def __init__(self, status: int, code: str, message: str,
                 retry_after: int | None = None, detail: dict | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.retry_after = retry_after
        self.detail = detail or {}


class ProviderUnavailable(EndpointError):
    """Every live provider failed. Carries attempts and votes, scrubbed."""

    def __init__(self, attempted_routes, votes=None, message=None):
        self.attempted_routes = attempted_routes or []
        self.votes = votes or []
        super().__init__(
            502, "provider_unavailable",
            message or "Every configured live provider failed. "
            "Attempts are recorded; no demo verdict was substituted.",
            detail={"attempted_routes": self.attempted_routes,
                    "route_attempts": self.attempted_routes,
                    "votes": self.votes})


def _env_get(env, name):
    value = env.get(name, "")
    if value in ("", None) and name.startswith("REPOSSITTER_"):
        value = env.get("REPOSITTER_" + name[len("REPOSSITTER_"):], "")
    return value


def _env_float(env, name, default, low, high):
    try:
        value = float(_env_get(env, name) or default)
    except (TypeError, ValueError):
        value = float(default)
    return max(low, min(high, value))


def _env_int(env, name, default, low, high):
    return int(_env_float(env, name, default, low, high))


@dataclass
class EndpointConfig:
    """Hosted limits, each overridable by environment variable."""

    env: dict = field(default_factory=lambda: os.environ)
    cors_origins: tuple = DEFAULT_CORS_ORIGINS
    classify_deadline_seconds: float = 90.0
    quorum_deadline_seconds: float = 90.0
    quorum_grace_seconds: float = 15.0
    chat_deadline_seconds: float = 90.0
    rate_limit_per_minute: int = 20
    chat_rate_limit_per_minute: int = 60
    global_rate_limit_per_minute: int = 120
    max_concurrent: int = 4
    max_body_bytes: int = 65536
    trust_proxy: bool = False
    allow_localhost_origins: bool = True
    provider_timeout_seconds: float = 75.0
    classify_hedge_delay_seconds: float = 5.0
    portal_completion_hedge_delay_seconds: float = 80.0
    portal_completion_max_tokens: int = 768
    portal_completion_provider_timeout_seconds: float = 88.0
    portal_queue_wait_seconds: float = 20.0
    model_queue_wait_seconds: float = 2.0
    demo_fallback: bool = True
    providers: tuple | None = None
    demo_mode: bool = False

    @property
    def allowed_origins(self):
        return self.cors_origins

    @property
    def configured_providers(self):
        if self.providers is not None:
            return tuple(self.providers)
        present = self.providers_configured()
        return tuple(n for n in CLASSIFY_ORDER if present.get(n))

    @property
    def demo(self):
        return bool(self.demo_mode or not self.configured_providers)

    @property
    def mode(self):
        return "demo" if self.demo else "live"
    static_dir: object = "auto"
    started_at: float = field(default_factory=time.time)

    @classmethod
    def from_env(cls, env=None) -> "EndpointConfig":
        env = os.environ if env is None else env
        origins = [o.strip().rstrip("/") for o in
                   str(_env_get(env, "REPOSSITTER_CORS_ORIGINS") or _env_get(env, "REPOSSITTER_ALLOWED_ORIGINS")).split(",")
                   if o.strip()]
        static = str(_env_get(env, "REPOSSITTER_STATIC_DIR")).strip()
        return cls(
            env=env,
            cors_origins=tuple(origins) if origins else DEFAULT_CORS_ORIGINS,
            classify_deadline_seconds=_env_float(
                env, "REPOSSITTER_CLASSIFY_DEADLINE_SECONDS", 90, 5, 90),
            quorum_deadline_seconds=_env_float(
                env, "REPOSSITTER_QUORUM_DEADLINE_SECONDS", 90, 5, 90),
            quorum_grace_seconds=_env_float(
                env, "REPOSSITTER_QUORUM_GRACE_SECONDS", 15, 0, 90),
            chat_deadline_seconds=_env_float(
                env, "REPOSSITTER_CHAT_DEADLINE_SECONDS", 90, 5, 90),
            rate_limit_per_minute=_env_int(
                env, "REPOSSITTER_RATE_LIMIT_PER_MINUTE", 20, 1, 10000),
            chat_rate_limit_per_minute=_env_int(
                env, "REPOSSITTER_CHAT_RATE_LIMIT_PER_MINUTE", 60, 1, 10000),
            global_rate_limit_per_minute=_env_int(
                env, "REPOSSITTER_GLOBAL_RATE_LIMIT_PER_MINUTE", 120, 1, 100000),
            max_concurrent=_env_int(
                env, "REPOSSITTER_MAX_CONCURRENT", 4, 1, 64),
            max_body_bytes=_env_int(
                env, "REPOSSITTER_MAX_BODY_BYTES", 65536, 1024, 262144),
            trust_proxy=str(_env_get(env, "REPOSSITTER_TRUST_PROXY")).strip()
            in ("1", "true", "yes"),
            static_dir=Path(static) if static else "auto",
            allow_localhost_origins=str(_env_get(
                env, "REPOSSITTER_ALLOW_LOCALHOST_ORIGINS")).strip().lower()
            not in ("0", "false", "no"),
            provider_timeout_seconds=_env_float(
                env, "REPOSSITTER_PROVIDER_TIMEOUT_SECONDS", 75, 5, 90),
            classify_hedge_delay_seconds=_env_float(
                env, "REPOSSITTER_CLASSIFY_HEDGE_DELAY_SECONDS", 5, 0, 60),
            portal_completion_hedge_delay_seconds=_env_float(
                env, "REPOSSITTER_PORTAL_COMPLETION_HEDGE_DELAY_SECONDS",
                80, 0, 85),
            portal_completion_max_tokens=_env_int(
                env, "REPOSSITTER_PORTAL_COMPLETION_MAX_TOKENS",
                768, 512, 2048),
            portal_completion_provider_timeout_seconds=_env_float(
                env,
                "REPOSSITTER_PORTAL_COMPLETION_PROVIDER_TIMEOUT_SECONDS",
                88, 5, 89),
            portal_queue_wait_seconds=_env_float(
                env, "REPOSSITTER_PORTAL_QUEUE_WAIT_SECONDS", 20, 0, 80),
            model_queue_wait_seconds=_env_float(
                env, "REPOSSITTER_MODEL_QUEUE_WAIT_SECONDS", 2, 0, 30),
            demo_fallback=str(_env_get(
                env, "REPOSSITTER_DEMO_FALLBACK")).strip().lower()
            not in ("0", "false", "no"),
            providers=tuple(
                n for n in CLASSIFY_ORDER
                if str(env.get(PROVIDER_ENV[n], "")).strip()),
            demo_mode=str(_env_get(
                env, "REPOSSITTER_DEMO_MODE")).strip().lower()
            in ("1", "true", "yes"),
        )

    def resolved_static_dir(self) -> Path | None:
        if self.static_dir is None:
            return None
        path = (ROOT / "web" / "dist" if self.static_dir == "auto"
                else Path(self.static_dir))
        return path if (path / "index.html").is_file() else None

    def providers_configured(self) -> dict:
        return {name: bool(str(self.env.get(env_name, "")).strip())
                for name, env_name in PROVIDER_ENV.items()}



# Deploy contract name used by render.yaml, Dockerfile and tests.
HostedConfig = EndpointConfig


def scrub_secrets(value, env=None):
    """Remove any configured secret value from a response payload."""
    env = os.environ if env is None else env
    secrets = [str(env.get(name, "")).strip() for name in SECRET_ENV_NAMES]
    secrets = [s for s in secrets if len(s) >= 8]
    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, "[redacted]")
        return re.sub(r"(?i)bearer\s+[A-Za-z0-9._\-]{8,}",
                      "Bearer [redacted]", value)
    if isinstance(value, dict):
        return {k: scrub_secrets(v, env) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrub_secrets(v, env) for v in value]
    return value


def scrub(value, env=None):
    return scrub_secrets(value, env)


def origin_allowed(origin, config=None) -> bool:
    config = config or EndpointConfig.from_env()
    origin = str(origin or "").strip().rstrip("/")
    if not origin:
        return False
    if origin in config.cors_origins:
        return True
    return bool(config.allow_localhost_origins and re.fullmatch(
        r"https?://(127\.0\.0\.1|localhost)(:\d+)?", origin))


def _safe_error(exc: Exception, env=None) -> str:
    return scrub_secrets(f"{type(exc).__name__}: {exc}", env)[:300]


PORTAL_COMPLETION_INSTRUCTIONS = (
    "Classify the GitHub issue. Reply with one JSON object only, keys: "
    "category (bug|feature|question|docs|other), priority "
    "(critical|high|medium|low), summary, suggested_labels, "
    "suggested_next_action. bug=broken behaviour, feature=new capability, "
    "question=asking how, docs=documentation problem. Keep summary under "
    "12 words and suggested_next_action under 8 words. No reasoning text."
)


def _provider_classifier(name: str, budget_seconds: float,
                         provider_timeout_seconds: float = 75.0,
                         portal_max_tokens: int = 512):
    if name == "portal-gemma":
        # Recorded Portal legs took 17 to 64 seconds. The per attempt
        # cap is 75 seconds inside the 90 second classify ceiling;
        # hedging starts fallback sooner instead of waiting serially.
        return PortalGemmaClassifier(
            max_tokens=portal_max_tokens,
            timeout_seconds=max(1.0, min(provider_timeout_seconds,
                                         budget_seconds)),
            deadline_seconds=max(1.0, budget_seconds))
    return GroqClassifier(
        instructions=INSTRUCTIONS, provider=name,
        model=PROVIDER_MODELS[name], max_attempts=1,
        timeout=max(1.0, budget_seconds), retry_wait=0)


def _run_provider(name, classifier, item, repo_slug, env,
                  prefer_portal_completion=False):
    attempt_started = time.monotonic()
    try:
        if name == "portal-gemma":
            if prefer_portal_completion:
                item = {**item,
                        "title": str(item.get("title", ""))[:200],
                        "body_excerpt": str(
                            item.get("body_excerpt", ""))[:1200]}
            result = classifier.classify(
                instructions=(PORTAL_COMPLETION_INSTRUCTIONS
                              if prefer_portal_completion else INSTRUCTIONS),
                item=item, repo_slug=repo_slug)
            payload = {
                "route": name, "model": result.model,
                "completion_id": result.completion_id,
                "attempts": result.attempts,
                "report": result.report.model_dump(),
            }
        else:
            outcome = classifier.classify(item=item, repo_slug=repo_slug)
            payload = {
                "route": name, "model": outcome.model or PROVIDER_MODELS[name],
                "prompt_tokens": outcome.prompt_tokens,
                "completion_tokens": outcome.completion_tokens,
                "attempts": outcome.attempts,
                "report": outcome.report.model_dump(),
            }
    except Exception as exc:
        attempt = {
            "route": name, "model": PROVIDER_MODELS.get(name, ""),
            "ok": False, "seconds": round(time.monotonic() - attempt_started, 3),
            "error": _safe_error(exc, env),
            "status": getattr(exc, "status", None),
        }
        nested = getattr(exc, "attempts", None)
        if nested:
            attempt["attempts"] = nested
        elif getattr(exc, "attempt", None):
            attempt["attempts"] = [exc.attempt]
        return None, attempt
    return payload, {
        "route": name, "model": payload["model"], "ok": True,
        "seconds": round(time.monotonic() - attempt_started, 3),
        "completion_id": payload.get("completion_id"),
        "attempts": payload.get("attempts", []),
    }



def demo_report(item, repo_slug="unknown/unknown"):
    """Deterministic labelled demo verdict. Never presented as live.

    Used only when no provider key is configured or every configured
    provider failed, so the judge path still returns a typed report
    whose route, summary and attempts state plainly that no model ran.
    """
    from .portal import CATEGORY_LABEL
    from .schemas import TriageReport
    category = signal_category(item, "v5")
    scores = signal_scores(item, "v5")
    label = CATEGORY_LABEL.get(category, "needs info")
    return TriageReport(
        item_number=item["number"], item_kind=item["kind"],
        title=item["title"], category=category, priority="medium",
        summary=("Demo mode heuristic verdict from deterministic "
                 f"maintainer intent signals {scores}. No model ran: "
                 "configure CORTENSOR_API_KEY on the server for live "
                 "Portal Gemma classification."),
        suggested_labels=[label],
        suggested_next_action=("Hold at the approval gate. Configure a "
                               "provider key for a live verdict before "
                               "acting on this demo result."))


def _portal_key_present(env):
    try:
        return portal_key_present(env)
    except TypeError:
        return portal_key_present()


def _record_portal_outcome(attempt, payload):
    """Bounded in memory evidence registry for Portal finishes.

    A late Portal finish after a hedged winner is recorded here and
    exposed through health as last_portal_outcome. It is never
    rewritten into the verdict that already returned.
    """
    global _PORTAL_IN_FLIGHT
    entry = {
        "route": "portal-gemma",
        "ok": bool(attempt.get("ok")),
        "status": attempt.get("status"),
        "error_code": attempt.get("error_code"),
        "seconds": attempt.get("seconds"),
        "queue_wait_seconds": attempt.get("queue_wait_seconds"),
        "completion_id": (payload or {}).get("completion_id")
        or attempt.get("completion_id"),
        "category": ((payload or {}).get("report") or {}).get("category"),
        "attempts": attempt.get("attempts", []),
        "recorded_at": round(time.time(), 3),
        "counted_in_verdict": bool(attempt.get("ok")),
    }
    with _PORTAL_EVIDENCE_LOCK:
        _PORTAL_EVIDENCE.append(entry)
        del _PORTAL_EVIDENCE[:-50]


def classify_item(item, repo_slug="unknown/unknown", portal=None, groq=None,
                  deadline_seconds=None, env=None, providers=None,
                  provider_timeout_seconds=None, demo_fallback=True,
                  config=None, hedge_delay_seconds=None,
                  prefer_portal_completion=False,
                  portal_queue_wait_seconds=None):
    """Hedged classify: Portal first, fallback staggered, first win.

    Portal starts at once. Each later provider starts after the hedge
    delay from the previous start, or immediately when an earlier
    provider fails. The first successful verdict wins; providers still
    pending at that moment are recorded as hedged out, never as a
    success or a dissenting vote. Total wall clock is capped at 90s.
    """
    if config is not None:
        env = config.env if env is None else env
        deadline_seconds = deadline_seconds or config.classify_deadline_seconds
        provider_timeout_seconds = (provider_timeout_seconds
                                    or config.provider_timeout_seconds)
        hedge_delay_seconds = (config.classify_hedge_delay_seconds
                               if hedge_delay_seconds is None
                               else hedge_delay_seconds)
        if prefer_portal_completion and hedge_delay_seconds == config.classify_hedge_delay_seconds:
            hedge_delay_seconds = config.portal_completion_hedge_delay_seconds
        if portal_queue_wait_seconds is None:
            portal_queue_wait_seconds = config.portal_queue_wait_seconds
        demo_fallback = demo_fallback and config.demo_fallback
        if (config.demo and portal is None and groq is None
                and providers is None):
            started = time.monotonic()
            return _demo_classify(item, repo_slug, started,
                                  min(90.0, float(deadline_seconds or 90.0)))
    env = os.environ if env is None else env
    deadline = min(90.0, max(0.1, float(deadline_seconds or 90.0)))
    hedge_delay = max(0.0, float(
        5.0 if hedge_delay_seconds is None else hedge_delay_seconds))
    if prefer_portal_completion:
        # Recorded Portal legs took 17 to 64 seconds. Completion mode
        # waits long enough for that range, while reserving the final
        # slice of the 90 second ceiling for a fallback verdict.
        completion_hedge = min(80.0, deadline - 10.0) if deadline > 20 else deadline * 0.75
        hedge_delay = max(hedge_delay, max(0.0, completion_hedge))
    portal_queue_wait = max(0.0, float(
        20.0 if portal_queue_wait_seconds is None
        else portal_queue_wait_seconds))
    portal_max_tokens = (
        config.portal_completion_max_tokens
        if prefer_portal_completion and config is not None
        else 768 if prefer_portal_completion else 512)
    started = time.monotonic()
    if providers is not None:
        chain = list(providers)
    else:
        chain = []
        if portal is not None:
            chain.append(("portal-gemma", portal))
        elif _portal_key_present(env):
            chain.append(("portal-gemma", None))
        for name in CLASSIFY_ORDER[1:]:
            if name == "groq" and groq is not None:
                chain.append((name, groq))
            elif str(env.get(PROVIDER_ENV[name], "")).strip():
                chain.append((name, None))
    if not chain and demo_fallback:
        return _demo_classify(item, repo_slug, started, deadline)
    if not chain:
        raise EndpointError(
            503, "no_provider_configured",
            "No classify provider key is configured on the server. Set "
            "CORTENSOR_API_KEY (Portal Gemma, primary) or GEMINI_API_KEY, "
            "GROQ_API_KEY or OPENROUTER_API_KEY in the server environment.")

    attempts = [None] * len(chain)
    pending = set()
    started_at = {}
    next_index = 0
    results = queue.Queue()

    def launch(index):
        # Provider construction and calls run on daemon threads. A
        # hanging provider can therefore never hold the response, the
        # handler thread, or the concurrency slot past the deadline.
        name, classifier = chain[index]
        started_at[index] = time.monotonic()
        pending.add(index)

        def worker():
            portal_slot = False
            queue_waited = 0.0
            try:
                if name == "portal-gemma":
                    queue_started = time.monotonic()
                    remaining = deadline - (queue_started - started)
                    wait_budget = max(0.0, min(
                        portal_queue_wait, remaining - 1.0))
                    portal_slot = _PORTAL_CLASSIFY_SEMAPHORE.acquire(
                        timeout=wait_budget)
                    queue_waited = time.monotonic() - queue_started
                    if not portal_slot:
                        payload = None
                        attempt = {
                            "route": name,
                            "model": PROVIDER_MODELS.get(name, ""),
                            "ok": False, "status": 503,
                            "error_code": "portal_queue_timeout",
                            "queue_wait_seconds": round(queue_waited, 3),
                            "seconds": round(queue_waited, 3),
                            "error": ("Portal classify queue wait exceeded; "
                                      "another Portal request was already "
                                      "in flight")}
                        results.put((index, payload, attempt))
                        return
                remaining = deadline - (time.monotonic() - started)
                clf = classifier or _provider_classifier(
                    name, max(0.1, remaining),
                    provider_timeout_seconds=float(
                        (config.portal_completion_provider_timeout_seconds
                         if prefer_portal_completion and config is not None
                         else 88.0)
                        if prefer_portal_completion
                        and name == "portal-gemma"
                        else provider_timeout_seconds or 75.0),
                    portal_max_tokens=portal_max_tokens)
                payload, attempt = _run_provider(
                    name, clf, item, repo_slug, env,
                    prefer_portal_completion=prefer_portal_completion)
                if name == "portal-gemma":
                    attempt["queue_wait_seconds"] = round(queue_waited, 3)
            except Exception as exc:  # construction failure is an attempt
                payload = None
                attempt = {
                    "route": name,
                    "model": PROVIDER_MODELS.get(name, ""),
                    "ok": False, "status": getattr(exc, "status", None),
                    "seconds": round(
                        time.monotonic() - started_at[index], 3),
                    "error": _safe_error(exc, env)}
                if name == "portal-gemma":
                    attempt["queue_wait_seconds"] = round(queue_waited, 3)
            finally:
                if portal_slot:
                    _PORTAL_CLASSIFY_SEMAPHORE.release()
            attempt["started_after_seconds"] = round(
                started_at[index] - started, 3)
            attempt["finished_after_seconds"] = round(
                time.monotonic() - started, 3)
            if name == "portal-gemma":
                _record_portal_outcome(attempt, payload)
            results.put((index, payload, attempt))

        threading.Thread(
            target=worker, daemon=True,
            name=f"repositter-classify-{name}").start()

    def pending_attempt(index, reason):
        name = chain[index][0]
        return {"route": name, "model": PROVIDER_MODELS.get(name, ""),
                "ok": False, "status": None,
                "seconds": round(time.monotonic() - started_at[index], 3),
                "started_after_seconds": round(started_at[index] - started, 3),
                "finished_after_seconds": round(time.monotonic() - started, 3),
                "error": reason, "hedged_out": True}

    launch(0)
    next_index = 1
    next_launch_at = started + hedge_delay
    while pending or next_index < len(chain):
        now = time.monotonic()
        elapsed = now - started
        if elapsed >= deadline:
            break
        timeout = deadline - elapsed
        if next_index < len(chain):
            timeout = min(timeout, max(0.0, next_launch_at - now))
        winner = None
        failed = False
        try:
            index, payload, attempt = results.get(
                timeout=max(0.0, timeout))
        except queue.Empty:
            pass
        else:
            pending.discard(index)
            attempts[index] = attempt
            if payload is not None:
                winner = (index, payload)
            else:
                failed = True
        if winner is not None:
            index, payload = winner
            for pending_index in list(pending):
                attempts[pending_index] = pending_attempt(
                    pending_index,
                    "still pending when a hedged provider succeeded; "
                    "not counted as success or dissent")
            for unstarted in range(next_index, len(chain)):
                attempts[unstarted] = {
                    "route": chain[unstarted][0],
                    "model": PROVIDER_MODELS.get(chain[unstarted][0], ""),
                    "ok": False, "status": None, "seconds": 0.0,
                    "error": "not started before hedged winner",
                    "hedged_out": True}
            return {
                "ok": True, "live": True, "mode": "live",
                "seconds": round(time.monotonic() - started, 3),
                "deadline_seconds": deadline,
                "hedged": len(chain) > 1,
                "hedge_delay_seconds": hedge_delay,
                "winner_route": chain[index][0],
                "portal_completion_requested": bool(prefer_portal_completion),
                "portal_completion_achieved": chain[index][0] == "portal-gemma",
                "attempt_ledger_version": 2,
                "fallback_used": index > 0,
                "fallback_from": [a for a in attempts[:index]
                                  if a and not a["ok"]],
                "demo": False,
                "route_attempts": attempts,
                **payload,
            }
        if next_index < len(chain) and (
                failed or time.monotonic() >= next_launch_at):
            launch(next_index)
            next_index += 1
            next_launch_at = time.monotonic() + hedge_delay

    for index in list(pending):
        if attempts[index] is None:
            attempts[index] = pending_attempt(
                index, f"deadline exceeded after {deadline:g}s; "
                       "attempt not counted")
    for index in range(next_index, len(chain)):
        if attempts[index] is None:
            attempts[index] = {
                "route": chain[index][0],
                "model": PROVIDER_MODELS.get(chain[index][0], ""),
                "ok": False, "status": None, "seconds": 0.0,
                "error": "deadline exceeded before attempt"}
    attempts = [a for a in attempts if a is not None]
    elapsed = time.monotonic() - started
    raise ProviderUnavailable(
        scrub_secrets(attempts, env),
        message=("Every configured classify provider failed or exceeded "
                 f"the {deadline:g}s deadline after "
                 f"{elapsed:.1f}s. No demo verdict was substituted."))


DEMO_NOTICE = (
    "Demo mode: no provider key is configured on this service, so this "
    "verdict is the deterministic signal heuristic only. No Portal, "
    "Gemini or Groq model call was made.")



def _demo_classify(item, repo_slug, started, deadline, attempts=None):
    return {"ok": True, "live": False, "demo": True, "mode": "demo",
            "route": "demo-heuristic",
            "model": "demo-heuristic (no model call)",
            "notice": DEMO_NOTICE,
            "seconds": round(time.monotonic() - started, 3),
            "deadline_seconds": deadline, "fallback_used": True,
            "route_attempts": attempts or [
                {"route": "demo-heuristic", "ok": True,
                 "error": "no provider key configured"}],
            "report": demo_report(item, repo_slug).model_dump()}


def demo_quorum(item, repo_slug="unknown/unknown"):
    """Labelled demo quorum: one heuristic vote, never fake routers."""
    started = time.time()
    report = demo_report(item, repo_slug)
    vote = {
        "router": "demo-heuristic", "model": "deterministic-signals",
        "ok": True, "category": report.category,
        "priority": report.priority,
        "seconds": round(time.time() - started, 3),
        "completion_id": None, "prompt_tokens": 0,
        "completion_tokens": 0, "error": None,
    }
    return {
        "ok": True, "live": False, "demo": True, "mode": "demo",
        "route": "quorum", "notice": DEMO_NOTICE,
        "consensus_category": report.category, "agreement": "single",
        "confidence": 1.0, "seconds": vote["seconds"],
        "votes": [vote], "dissent": [], "report": report.model_dump(),
        "routers_configured": [],
    }


def quorum_item(item, repo_slug="unknown/unknown", deadline_seconds=None,
                env=None, routers=None, demo_fallback=True, config=None,
                prefer_portal_completion=False):
    """Quorum over configured routers only, bounded by a deadline.

    With no router key configured, returns the clearly labelled demo
    quorum unless demo_fallback is disabled, in which case it is a 503.
    """
    if config is not None:
        env = config.env if env is None else env
        deadline_seconds = deadline_seconds or config.quorum_deadline_seconds
        demo_fallback = demo_fallback and config.demo_fallback
        if config.demo and routers is None:
            return demo_quorum(item, repo_slug)
    env = os.environ if env is None else env
    deadline = min(90.0, max(0.1, float(deadline_seconds or 90.0)))
    if routers is None:
        routers = env_routers(
            env=env, timeout_seconds=deadline,
            portal_max_tokens=(
                config.portal_completion_max_tokens
                if prefer_portal_completion and config is not None
                else 768 if prefer_portal_completion else 512),
            prefer_portal_completion=prefer_portal_completion)
    if not routers:
        if demo_fallback:
            return demo_quorum(item, repo_slug)
        raise EndpointError(
            503, "no_provider_configured",
            "No quorum router key is configured on the server. Set "
            "CORTENSOR_API_KEY, GEMINI_API_KEY or GROQ_API_KEY in the "
            "server environment.")
    started = time.time()
    try:
        result = quorum_classify(
            item, repo_slug, routers=routers, deadline_seconds=deadline,
            grace_seconds=(80.0 if prefer_portal_completion else
                           config.quorum_grace_seconds
                           if config is not None else None))
    except RuntimeError as exc:
        raise EndpointError(
            502, "all_routers_failed",
            scrub_secrets(str(exc), env)[:400],
            detail={"seconds": round(time.time() - started, 3),
                    "deadline_seconds": deadline,
                    "votes": [v.public() for v in
                              getattr(exc, "votes", [])]}) from None
    return {"ok": True, "live": True, "demo": False, "mode": "live",
            "route": "quorum",
            "deadline_seconds": deadline,
            "portal_completion_requested": bool(prefer_portal_completion),
            "quorum_grace_seconds": (80.0 if prefer_portal_completion else
                                     config.quorum_grace_seconds
                                     if config is not None else 15.0),
            "routers_configured": [name for name, _ in routers],
            **scrub_secrets(result.public(), env)}


def chat_item(message, history=None, config=None, classify_fn=None):
    config = config or EndpointConfig.from_env()
    if classify_fn is None:
        def classify_fn(item):
            return quorum_item(
                item, "unknown/unknown",
                deadline_seconds=config.chat_deadline_seconds,
                env=config.env, demo_fallback=config.demo_fallback,
                config=config)
    out = dict(chat_reply(message, history or [], classify_fn=classify_fn))
    demo = bool(config.demo)
    out.update({"mode": "demo" if demo else "live", "demo": demo,
                "live": not demo})
    if demo:
        out["notice"] = DEMO_NOTICE
        if out.get("intent") == "classify":
            out["reply"] = "[Demo mode, heuristic only] " + out["reply"]
    return out


def hosted_chat(message, history=None, config=None):
    """Grounded chat whose classify intent uses the hosted quorum.

    Grounded fact intents answer with no key. A classify turn with no
    router key returns the labelled demo quorum verdict, stated in the
    reply itself, never presented as a live model vote.
    """
    return chat_item(message, history, config=config)



RIVAL_GAPS = [
    {"feature": "repo label semantics profile",
     "gap": "Verdicts are conditioned on how this repository's "
            "maintainers actually label each surface cell, learned "
            "from disjoint labelled history. A generic classifier "
            "has no repo memory to condition on."},
    {"feature": "Portal Gemini Groq quorum with dissent and deadline",
     "gap": "Three routers vote concurrently under one deadline; "
            "dissent and failures stay in the result. A single "
            "model demo cannot show disagreement or absorb a "
            "capacity failure in public."},
    {"feature": "secondary taxonomy",
     "gap": "Boundary issues carry a second category for the held "
            "proposal, so docs titled enhancements and symptom "
            "questions are not forced into one wrong label."},
    {"feature": "correction learning updates the profile",
     "gap": "A maintainer correction updates the semantics profile "
            "cell in the open, before and after counts shown. "
            "Static demos learn nothing from the maintainer."},
    {"feature": "approval gate",
     "gap": "Every proposed label is held with zero GitHub writes "
            "until a human approves. Chat and demo flows cannot "
            "execute a write."},
    {"feature": "verifier hashes",
     "gap": "The closed loop result carries a SHA256 over its "
            "canonical core plus approval artifact hashes, so a "
            "judge can recompute and check nothing was edited."},
    {"feature": "chat memory",
     "gap": "Chat explains the verdict, records the correction and "
            "recalls it later in the same conversation, grounded "
            "in the quorum votes rather than free form text."},
]

_DEMO_SEED_ROWS = [
    {"number": 1, "title": "Crash with traceback on startup",
     "body_excerpt": "exception regression", "category": "bug"},
    {"number": 2, "title": "Polling fails with our proxy, is this intended?",
     "body_excerpt": "not sure if supported, workaround?",
     "category": "question"},
    {"number": 3, "title": "Docs: how to enable polling",
     "body_excerpt": "documentation example needed", "category": "docs"},
    {"number": 4, "title": "Add support for webhook retries",
     "body_excerpt": "feature request please add", "category": "feature"},
    {"number": 5, "title": "Sync error after upgrade, expected behaviour?",
     "body_excerpt": "is this intended or a bug", "category": "question"},
    {"number": 6, "title": "README example is wrong",
     "body_excerpt": "documentation typo", "category": "docs"},
]


def _canonical_hash(payload) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                     default=str).encode()
    return hashlib.sha256(raw).hexdigest()


def closed_loop_item(item, repo_slug="unknown/unknown", config=None,
                     correction_category=None, profile_sample=None,
                     routers=None):
    """Integrated moat demo: profile, quorum, secondary, correction,
    gate, hashes and chat memory in one bounded flow.

    Live routers vote when keys are configured; otherwise the quorum
    step is the labelled demo vote. The semantics profile is built
    from a caller supplied labelled sample, or from clearly labelled
    illustrative seed rows when none is supplied. No GitHub write
    occurs at any step.
    """
    from .benchmark import secondary_category
    from .portal import CATEGORY_LABEL
    from .taxonomy import (apply_correction, build_semantics_profile,
                           secondary_question_proposal, surface_cell)
    from .v10_classifier import classify_v10

    config = config or EndpointConfig.from_env()
    started = time.time()
    sample = profile_sample or _DEMO_SEED_ROWS
    profile_source = ("caller supplied labelled sample" if profile_sample
                      else "illustrative seed rows, not maintainer history")
    profile_before = build_semantics_profile(repo_slug, sample)
    cell = surface_cell(item)
    taxonomy = classify_v10(item, profile_before)
    secondary = (taxonomy.get("secondary_question")
                 or secondary_question_proposal(item, taxonomy["predicted"])
                 or secondary_category(item, taxonomy["predicted"]))

    quorum_error = None
    try:
        quorum = quorum_item(
            item, repo_slug,
            deadline_seconds=config.quorum_deadline_seconds,
            env=config.env, routers=routers, config=config)
    except ProviderUnavailable as exc:
        quorum = {"ok": False, "live": False, "demo": False,
                  "mode": "live", "votes": exc.votes,
                  "dissent": [], "consensus_category": None,
                  "agreement": "no-router-answered"}
        quorum_error = str(exc)
    consensus = quorum.get("consensus_category") or taxonomy["predicted"]
    verdict_source = ("quorum" if quorum.get("consensus_category")
                      else "taxonomy fallback after quorum failure")
    if secondary == consensus:
        secondary = secondary_category(item, consensus)
    labels = [CATEGORY_LABEL.get(consensus, "needs info")]
    if secondary and CATEGORY_LABEL.get(secondary) not in labels:
        labels.append(CATEGORY_LABEL.get(secondary, secondary))
    gate = {"held": True, "approved": False, "github_write_calls": 0,
            "proposed_labels": labels,
            "approval_required": "maintainer approval outside chat/demo",
            "chat_can_execute_write": False}

    correction_to = correction_category or secondary or consensus
    if correction_to not in ("bug", "feature", "docs", "question"):
        raise _invalid("Field correction_category must be bug, feature, "
                       "docs or question.")
    correction = {"repo": repo_slug, "cell": cell,
                  "from_category": consensus, "to_category": correction_to,
                  "simulated": correction_category is None}
    profile_after = apply_correction(profile_before, correction)

    verdict = {**quorum, "consensus_category": consensus,
               "report": quorum.get("report") or demo_report(
                   item, repo_slug).model_dump(),
               "surface_cell": cell, "repo": repo_slug}
    history = [{"verdict": verdict}]
    chat_turns = []
    for message in ("why did this verdict win?",
                    f"actually it is a {correction_to}",
                    "summarise the conversation so far"):
        turn = chat_reply(message, history)
        chat_turns.append({"message": message, "intent": turn["intent"],
                           "reply": turn["reply"],
                           "grounding": turn["grounding"]})
        history.append({k: turn[k] for k in
                        ("verdict", "correction", "note") if k in turn})

    core = {"repo": repo_slug, "item": item, "cell": cell,
            "taxonomy": taxonomy, "consensus": consensus,
            "secondary": secondary, "gate": gate,
            "correction": correction,
            "profile_after_n": profile_after.get("n"),
            "corrections_applied": profile_after.get(
                "corrections_applied")}
    manifest = ROOT / "runs" / "approval-hashes.json"
    hashes = {
        "closed_loop_core_sha256": _canonical_hash(core),
        "canonicalisation": "json sort_keys, separators , and :",
        "approval_manifest_sha256": (
            hashlib.sha256(manifest.read_bytes()).hexdigest()
            if manifest.is_file() else None),
        "approval_manifest_present": manifest.is_file(),
    }
    return {
        "ok": True, "live": bool(quorum.get("live")),
        "demo": bool(quorum.get("demo")), "mode": quorum.get("mode"),
        "notice": quorum.get("notice"),
        "seconds": round(time.time() - started, 3),
        "deadline_seconds": config.quorum_deadline_seconds,
        "steps": [
            {"step": "repo label semantics profile",
             "profile_source": profile_source,
             "repo": repo_slug, "n": profile_before["n"],
             "surface_cell": cell,
             "cell_counts": (profile_before["cells"].get(cell) or {})
             .get("counts", {}),
             "prior": profile_before["prior"]},
            {"step": "taxonomy and secondary category",
             "taxonomy": taxonomy, "secondary_category": secondary},
            {"step": "quorum dissent deadline", "quorum": quorum,
             "quorum_error": quorum_error,
             "verdict_source": verdict_source},
            {"step": "approval gate", "gate": gate},
            {"step": "correction learning updates profile",
             "correction": correction,
             "profile_before": {"n": profile_before["n"],
                                "corrections_applied": profile_before.get(
                                    "corrections_applied", 0),
                                "cell": profile_before["cells"].get(cell)},
             "profile_after": {"n": profile_after["n"],
                               "corrections_applied": profile_after.get(
                                   "corrections_applied", 0),
                               "cell": profile_after["cells"].get(cell)}},
            {"step": "chat memory", "turns": chat_turns},
            {"step": "verifier hashes", "hashes": hashes},
        ],
        "consensus_category": consensus,
        "secondary_category": secondary,
        "surface_cell": cell,
        "gate": gate,
        "hashes": hashes,
        "rival_gaps": RIVAL_GAPS,
    }


def health_payload(config: EndpointConfig) -> dict:
    providers = config.providers_configured()
    classify_order = [n for n in CLASSIFY_ORDER if providers[n]]
    quorum_order = [n for n in QUORUM_ORDER if providers[n]]
    return {
        "ok": True,
        "service": SERVICE,
        "version": VERSION,
        "live": not config.demo,
        "demo": config.demo,
        "mode": config.mode,
        "notice": DEMO_NOTICE if config.demo else (
            "Live mode: provider keys stay in the server environment; "
            "none is exposed to the browser."),
        "uptime_seconds": round(time.time() - config.started_at, 1),
        "routes": ["/classify", "/quorum", "/chat"],
        "extra_routes": ["GET /", "GET /health",
                         "POST /demo/closed-loop"],
        "dashboard_served": config.resolved_static_dir() is not None,
        "providers": {n: providers[n] for n in QUORUM_ORDER},
        "providers_configured": providers,
        "portal_key_present": providers["portal-gemma"],
        "primary_route": classify_order[0] if classify_order else None,
        "classify_fallback_order": classify_order,
        "quorum_routers": quorum_order,
        "models": {n: PROVIDER_MODELS[n] for n in classify_order},
        "limits": {
            "classify_deadline_seconds": config.classify_deadline_seconds,
            "quorum_deadline_seconds": config.quorum_deadline_seconds,
            "quorum_grace_seconds": config.quorum_grace_seconds,
            "chat_deadline_seconds": config.chat_deadline_seconds,
            "classify_hedge_delay_seconds":
                config.classify_hedge_delay_seconds,
            "portal_completion_hedge_delay_seconds":
                config.portal_completion_hedge_delay_seconds,
            "portal_completion_max_tokens":
                config.portal_completion_max_tokens,
            "portal_completion_provider_timeout_seconds":
                config.portal_completion_provider_timeout_seconds,
            "portal_queue_wait_seconds": config.portal_queue_wait_seconds,
            "portal_max_concurrent": 1,
            "model_queue_wait_seconds": config.model_queue_wait_seconds,
            "rate_limit_per_minute": config.rate_limit_per_minute,
            "chat_rate_limit_per_minute": config.chat_rate_limit_per_minute,
            "max_concurrent": config.max_concurrent,
            "max_body_bytes": config.max_body_bytes,
        },
        "last_portal_outcome": (_PORTAL_EVIDENCE[-1]
                                if _PORTAL_EVIDENCE else None),
        "portal_evidence_registry": "in memory, last 50, lost on restart",
        "demo_fallback": config.demo_fallback,
        "keys_in_browser": False,
        "github_writes": "never from this endpoint; approval gate only",
    }


class RateLimiter:
    """Sliding window limiter keyed by (bucket, client)."""

    def __init__(self, clock=None):
        self._hits: dict = {}
        self._lock = threading.Lock()
        self._clock = clock or time.monotonic

    def allow(self, key, limit, window=60.0):
        retry = self.check("allow", str(key), limit, window)
        return (retry is None, retry or 0)

    def check(self, bucket: str, client: str, limit: int,
              window: float = 60.0) -> int | None:
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault((bucket, client), deque())
            while hits and hits[0] <= now - window:
                hits.popleft()
            if len(hits) >= limit:
                return max(1, int(hits[0] + window - now) + 1)
            hits.append(now)
            if len(self._hits) > 4096:
                for key in [k for k, v in self._hits.items() if not v]:
                    del self._hits[key]
            return None


def _invalid(message, code="invalid_request"):
    return EndpointError(400, code, message)


def _validate_item(payload: dict) -> tuple[dict, str]:
    title = payload.get("title", "")
    if not isinstance(title, str) or not title.strip():
        raise _invalid("Field title is required and must not be empty.", "title_required")
    title = title.strip()
    if len(title) > 300:
        raise _invalid("Field title exceeds 300 characters.")
    kind = payload.get("kind", "issue")
    if not isinstance(kind, str) or kind.strip().lower() not in (
            "issue", "pull_request", "pr"):
        raise _invalid("Field kind must be issue or pull_request.", "invalid_kind")
    kind = kind.strip().lower()
    number = payload.get("number", 0)
    if isinstance(number, bool):
        raise _invalid("Field number must be an integer.", "invalid_number")
    try:
        number = int(number)
    except (TypeError, ValueError):
        raise _invalid("Field number must be an integer.", "invalid_number") from None
    if number < 0 or number > 10_000_000:
        raise _invalid("Field number is out of range.", "invalid_number")
    repo = payload.get("repo", "unknown/unknown")
    if not isinstance(repo, str) or len(repo) > 120 or not re.fullmatch(
            r"[\w.\-]+/[\w.\-]+", repo.strip()):
        repo = "unknown/unknown"
    else:
        repo = repo.strip()
    body = payload.get("body", "")
    if not isinstance(body, str):
        raise _invalid("Field body must be a string.")
    if len(body) > 12000:
        raise _invalid("Field body exceeds 12000 characters.")
    labels = payload.get("labels") or []
    if not isinstance(labels, list) or not all(
            isinstance(x, str) for x in labels):
        raise _invalid("Field labels must be a list of strings.")
    labels = labels[:20]
    item = {
        "number": number,
        "kind": "pull_request" if kind in ("pull_request", "pr") else "issue",
        "title": title,
        "body_excerpt": body[:6000],
        "labels": [x[:60] for x in labels],
        "author": str(payload.get("author", ""))[:80],
        "created_at": str(payload.get("created_at", ""))[:40],
        "comments": 0,
    }
    return item, repo


def _validate_chat(payload: dict) -> tuple[str, list]:
    message = payload.get("message", "")
    if not isinstance(message, str) or not message.strip():
        raise _invalid("Field message is required and must not be empty.")
    if len(message) > 4000:
        raise _invalid("Field message exceeds 4000 characters.")
    history = payload.get("history", [])
    if not isinstance(history, list) or len(history) > 50 or not all(
            isinstance(turn, dict) for turn in history):
        raise _invalid(
            "Field history must be a list of at most 50 turn objects.")
    trimmed = [turn for turn in history[-20:]
               if len(json.dumps(turn)) <= 8192]
    return message.strip(), trimmed


def _chat_is_expensive(message: str) -> bool:
    low = message.strip().lower()
    return low.startswith("classify") or len(message) > 80


def _run_with_hard_deadline(fn, deadline_seconds, route):
    """Run model work on a daemon thread with a hard wall deadline.

    Provider level deadlines should return first. This is the last
    guard: even if a route function itself hangs, the handler gets a
    504 by the hard deadline and releases its concurrency slot. The
    abandoned daemon thread may finish later; its result is discarded
    and never presented as a verdict.
    """
    results = queue.Queue(maxsize=1)

    def worker():
        try:
            results.put((True, fn()))
        except BaseException as exc:  # re-raised in handler thread
            results.put((False, exc))

    threading.Thread(
        target=worker, daemon=True,
        name=f"repositter-hard-deadline-{route}").start()
    try:
        ok, value = results.get(
            timeout=max(0.01, float(deadline_seconds)))
    except queue.Empty:
        raise EndpointError(
            504, "deadline_exceeded",
            f"Live {route} exceeded the hard "
            f"{float(deadline_seconds):g}s deadline. No demo verdict "
            "was substituted; recorded replay stays available on "
            "the dashboard.",
            detail={"seconds": round(float(deadline_seconds), 3),
                    "deadline_seconds": float(deadline_seconds),
                    "route_attempts": [], "attempted_routes": []})
    if ok:
        return value
    raise value


def make_handler(classify_fn=None, quorum_fn=None, chat_fn=None, config=None):
    config = config or EndpointConfig.from_env()
    limiter = RateLimiter()
    semaphore = threading.BoundedSemaphore(config.max_concurrent)

    def default_classify(item, repo, prefer_portal_completion=False):
        return classify_item(
            item, repo, deadline_seconds=config.classify_deadline_seconds,
            env=config.env,
            provider_timeout_seconds=config.provider_timeout_seconds,
            demo_fallback=config.demo_fallback, config=config,
            prefer_portal_completion=prefer_portal_completion)

    def default_quorum(item, repo, prefer_portal_completion=False):
        return quorum_item(
            item, repo, deadline_seconds=config.quorum_deadline_seconds,
            env=config.env, demo_fallback=config.demo_fallback,
            config=config,
            prefer_portal_completion=prefer_portal_completion)

    def default_chat(message, history):
        return hosted_chat(message, history, config=config)

    classify_fn = classify_fn or default_classify
    quorum_fn = quorum_fn or default_quorum
    chat_fn = chat_fn or default_chat

    class Handler(BaseHTTPRequestHandler):
        server_version = "RepoSitterLive/1.0"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            pass

        def _client(self) -> str:
            if config.trust_proxy:
                forwarded = self.headers.get("X-Forwarded-For", "")
                if forwarded:
                    return forwarded.split(",")[0].strip()[:64]
            return self.client_address[0] if self.client_address else "?"

        def _cors_origin(self) -> str:
            origin = self.headers.get("Origin", "").strip().rstrip("/")
            if not origin:
                return ""
            if origin in config.cors_origins:
                return origin
            if config.allow_localhost_origins and re.fullmatch(
                    r"https?://(127\.0\.0\.1|localhost)(:\d+)?", origin):
                return origin
            return ""

        def _headers(self, code, content_type, length, extra=None):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("X-Request-Id", self._request_id)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            origin = self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods",
                                 "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers",
                                 "Content-Type")
                self.send_header("Access-Control-Allow-Private-Network",
                                 "true")
                self.send_header("Access-Control-Max-Age", "600")
                self.send_header("Vary", "Origin")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()

        def _send_json(self, code, payload, extra=None):
            payload = scrub_secrets(payload, config.env)
            if isinstance(payload, dict):
                payload = {"request_id": self._request_id, **payload}
            raw = json.dumps(payload).encode()
            self._headers(code, "application/json", len(raw), extra)
            if self.command != "HEAD":
                self.wfile.write(raw)
            self._status = code

        def _send_error(self, err: EndpointError):
            extra = {"Retry-After": str(err.retry_after)} if err.retry_after else {}
            if err.status == 405:
                extra["Allow"] = "GET, HEAD, POST, OPTIONS"
            self._send_json(err.status, {
                "ok": False, "error": err.code, "message": str(err),
                **err.detail}, extra)

        def _log(self, started):
            print(json.dumps({
                "service": SERVICE, "method": self.command,
                "path": urlsplit(self.path).path,
                "status": getattr(self, "_status", 0),
                "ms": round((time.time() - started) * 1000),
                "request_id": self._request_id,
            }), flush=True)

        def _read_json(self) -> dict:
            content_type = (self.headers.get("Content-Type") or "")
            if content_type.split(";")[0].strip().lower() \
                    != "application/json":
                raise EndpointError(
                    415, "unsupported_media_type",
                    "Content-Type must be application/json.")
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise EndpointError(400, "invalid_content_length",
                                    "Content-Length must be an integer.")
            if length < 0:
                raise EndpointError(400, "invalid_content_length",
                                    "Content-Length must not be negative.")
            if length > config.max_body_bytes:
                raise EndpointError(
                    413, "body_too_large",
                    f"Request body exceeds {config.max_body_bytes} bytes.")
            raw = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(raw or b"{}")
            except (ValueError, UnicodeDecodeError):
                raise EndpointError(400, "invalid_json",
                                    "Request body must be valid JSON.")
            if not isinstance(payload, dict):
                raise EndpointError(400, "invalid_body",
                                    "JSON object body required.")
            return payload

        def _rate_limit(self, bucket, limit, client=None):
            retry = limiter.check(bucket, client or self._client(), limit)
            if retry is not None:
                raise EndpointError(
                    429, "rate_limited",
                    f"Rate limit reached for {bucket}. Retry after "
                    f"{retry} seconds. Recorded replay stays available "
                    "on the dashboard.", retry_after=retry)

        def _model_work(self, fn, hard_deadline_seconds=91.0,
                        route="classify"):
            self._rate_limit("model-global",
                             config.global_rate_limit_per_minute,
                             client="all")
            if not semaphore.acquire(timeout=config.model_queue_wait_seconds):
                raise EndpointError(
                    503, "busy",
                    "All live classify slots are busy. Retry shortly; "
                    "recorded replay stays available on the dashboard.",
                    retry_after=5)
            try:
                return _run_with_hard_deadline(
                    fn, hard_deadline_seconds, route)
            finally:
                # Released even when the worker is abandoned at the
                # hard deadline, so hanging providers cannot exhaust
                # every live slot for later judges.
                semaphore.release()

        def _serve_static(self, path: str) -> bool:
            static = config.resolved_static_dir()
            if static is None:
                return False
            if path in ("", "/", "/repositter", "/repositter/"):
                rel = "index.html"
            elif path.startswith("/repositter/"):
                rel = path[len("/repositter/"):]
            else:
                rel = path.lstrip("/")
            rel = unquote(rel)
            target = (static / rel).resolve()
            root = static.resolve()
            if target != root and root not in target.parents:
                return False
            if not target.is_file():
                if "." in Path(rel).name:
                    return False
                target = static / "index.html"
            raw = target.read_bytes()
            content_type = (mimetypes.guess_type(target.name)[0]
                            or "application/octet-stream")
            cache = ("public, max-age=31536000, immutable"
                     if "/assets/" in f"/{rel}" else "no-cache")
            self._headers(200, content_type, len(raw), {
                "Cache-Control": cache,
                "Content-Security-Policy": (
                    "default-src 'self'; script-src 'self'; "
                    "style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data:; font-src 'self'; "
                    "connect-src 'self' https: http://127.0.0.1:* "
                    "http://localhost:*; frame-ancestors 'none'"),
            })
            if self.command != "HEAD":
                self.wfile.write(raw)
            self._status = 200
            return True

        def do_OPTIONS(self):
            self._request_id = uuid.uuid4().hex[:16]
            started = time.time()
            try:
                if self._cors_origin():
                    self._headers(204, "text/plain", 0)
                    self._status = 204
                else:
                    self._send_error(EndpointError(
                        403, "origin_not_allowed",
                        "This origin is not on the CORS allowlist."))
            finally:
                self._log(started)

        def do_GET(self):
            self._request_id = uuid.uuid4().hex[:16]
            started = time.time()
            try:
                path = urlsplit(self.path).path.rstrip("/") or "/"
                if path in ("/health", "/healthz", "/api/health"):
                    self._send_json(200, health_payload(config),
                                    {"Cache-Control": "no-store"})
                elif path in API_ROUTES or path.startswith("/api/"):
                    self._send_error(EndpointError(
                        405, "method_not_allowed",
                        f"{path} accepts POST with a JSON body."))
                elif not self._serve_static(path):
                    if path == "/":
                        self._send_json(200, health_payload(config))
                    else:
                        self._send_error(EndpointError(
                            404, "not_found", f"No route for {path}."))
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                self._log(started)

        do_HEAD = do_GET

        def _method_not_allowed(self):
            self._request_id = uuid.uuid4().hex[:16]
            started = time.time()
            try:
                self._send_error(EndpointError(
                    405, "method_not_allowed",
                    f"{self.command} is not supported on this service."))
                # Allow header is added by _send_error caller contract:
            finally:
                self._log(started)

        do_PUT = _method_not_allowed
        do_PATCH = _method_not_allowed
        do_DELETE = _method_not_allowed

        def do_POST(self):
            self._request_id = uuid.uuid4().hex[:16]
            started = time.time()
            try:
                path = urlsplit(self.path).path.rstrip("/") or "/"
                if path.startswith("/api/"):
                    path = path[len("/api"):]
                if path not in API_ROUTES:
                    raise EndpointError(404, "not_found",
                                        f"No route for {path}.")
                payload = self._read_json()
                if path == "/chat":
                    message, history = _validate_chat(payload)
                    self._rate_limit("chat",
                                     config.chat_rate_limit_per_minute)
                    if _chat_is_expensive(message):
                        self._rate_limit("model",
                                         config.rate_limit_per_minute)
                        result = self._model_work(
                            lambda: chat_fn(message, history),
                            hard_deadline_seconds=min(
                                91.0, config.chat_deadline_seconds + 1),
                            route="chat")
                    else:
                        result = chat_fn(message, history)
                    self._send_json(200, result)
                    return
                item, repo = _validate_item(payload)
                self._rate_limit("model", config.rate_limit_per_minute)
                if path == "/demo/closed-loop":
                    sample = payload.get("profile_sample")
                    if sample is not None and (
                            not isinstance(sample, list)
                            or len(sample) > 200 or not all(
                                isinstance(r, dict) for r in sample)):
                        raise _invalid(
                            "Field profile_sample must be a list of at "
                            "most 200 labelled rows.")
                    result = self._model_work(
                        lambda: closed_loop_item(
                            item, repo, config=config,
                            correction_category=payload.get(
                                "correction_category"),
                            profile_sample=sample),
                        hard_deadline_seconds=min(
                            95.0, config.quorum_deadline_seconds + 5),
                        route="closed-loop")
                else:
                    prefer_portal_completion = payload.get(
                        "prefer_portal_completion", False)
                    if not isinstance(prefer_portal_completion, bool):
                        raise _invalid(
                            "Field prefer_portal_completion must be a boolean.")
                    route_deadline = (
                        config.quorum_deadline_seconds
                        if path == "/quorum"
                        else config.classify_deadline_seconds)
                    if path == "/quorum":
                        if "prefer_portal_completion" in inspect.signature(
                                quorum_fn).parameters:
                            call = lambda: quorum_fn(
                                item, repo,
                                prefer_portal_completion=prefer_portal_completion)
                        else:
                            call = lambda: quorum_fn(item, repo)
                    elif "prefer_portal_completion" in inspect.signature(
                            classify_fn).parameters:
                        call = lambda: classify_fn(
                            item, repo,
                            prefer_portal_completion=prefer_portal_completion)
                    else:
                        call = lambda: classify_fn(item, repo)
                    result = self._model_work(
                        call,
                        hard_deadline_seconds=min(
                            91.0, route_deadline + 1),
                        route=path.lstrip("/"))
                self._send_json(200, result)
            except EndpointError as err:
                self._send_error(err)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as exc:
                self._send_error(EndpointError(
                    500, "internal_error",
                    "Live endpoint error. Recorded replay stays "
                    "available on the dashboard.",
                    detail={"error_type": type(exc).__name__}))
            finally:
                self._log(started)

    return Handler


class _DaemonThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True


def make_server(host="127.0.0.1", port=8765, config=None, **handler_kwargs):
    config = config or EndpointConfig.from_env()
    return _DaemonThreadingHTTPServer(
        (host, port), make_handler(config=config, **handler_kwargs))


def serve(host=None, port=None, config=None):
    host = host or os.environ.get("HOST") or "127.0.0.1"
    port = int(port or os.environ.get("PORT") or 8765)
    server = make_server(host, port, config=config)
    print(f"{SERVICE} listening on http://{host}:{port} "
          f"routes=/health,/classify,/quorum,/chat", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
