"""Multi router classify voting: Portal Gemma, Groq and Gemini.

Quorum style proof for RepoSitter: the same item is classified
independently by up to three routers concurrently. Every vote is kept,
including dissent and router failures, with per router latency. The
consensus category is the majority vote; a tie is broken by router
precedence Portal, then Gemini, then Groq, and the tie is stated in the
result rather than hidden. A failed router never fails the quorum while
at least one router answered, which is the capacity lesson of finding
F21 applied across providers. No key is ever echoed: Portal needs
CORTENSOR_API_KEY in the environment, Groq and Gemini use their env
keys or the local credential surrogate, exactly like the benchmark.
"""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field

from .benchmark import CALIBRATED_INSTRUCTIONS, GroqClassifier
from .portal import PortalGemmaClassifier, portal_key_present

ROUTER_PRECEDENCE = ["portal-gemma", "gemini", "groq"]

# Provider name to the environment variable that must hold its key for a
# hosted deployment. Local proof runs may use the credential surrogate
# instead (see default_routers); env_routers is the hosted contract.
PROVIDER_ENV_KEYS = {
    "portal-gemma": "CORTENSOR_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
}


class NoRouterAnswered(RuntimeError):
    """Every router failed. Carries the votes so failures stay visible."""

    def __init__(self, votes):
        self.votes = votes
        super().__init__("no router answered: " + "; ".join(
            f"{v.router}: {v.error}" for v in votes))


@dataclass
class RouterVote:
    router: str
    model: str
    ok: bool
    category: str | None = None
    priority: str | None = None
    seconds: float = 0.0
    completion_id: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    error: str | None = None
    report: dict | None = None
    attempts: list = field(default_factory=list)
    status: int | None = None
    request_id: str | None = None

    def public(self) -> dict:
        out = {
            "router": self.router, "model": self.model, "ok": self.ok,
            "category": self.category, "priority": self.priority,
            "seconds": self.seconds, "completion_id": self.completion_id,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "error": self.error,
        }
        if self.attempts:
            out["attempts"] = self.attempts
        if self.status is not None:
            out["status"] = self.status
        if self.request_id is not None:
            out["request_id"] = self.request_id
        return out


@dataclass
class QuorumResult:
    consensus_category: str
    agreement: str  # unanimous | majority | tie-broken | single
    confidence: float
    votes: list[RouterVote] = field(default_factory=list)
    dissent: list[dict] = field(default_factory=list)
    report: dict | None = None
    seconds: float = 0.0

    def public(self) -> dict:
        return {
            "consensus_category": self.consensus_category,
            "agreement": self.agreement,
            "confidence": self.confidence,
            "seconds": self.seconds,
            "votes": [v.public() for v in self.votes],
            "dissent": self.dissent,
            "report": self.report,
        }


PORTAL_COMPLETION_SUFFIX = (
    " Keep summary under 12 words and suggested_next_action under "
    "8 words. Return the JSON object only, with no reasoning text."
)


def _portal_vote(item, repo_slug, classifier=None, timeout_seconds=None,
                 portal_max_tokens=512,
                 prefer_portal_completion=False) -> RouterVote:
    started = time.monotonic()
    try:
        # timeout_seconds is the overall quorum deadline. Cap one
        # Portal attempt at 75 seconds (recorded legs 17 to 64) so a
        # transient retry can use the remaining deadline window.
        overall = timeout_seconds or 180.0
        clf = classifier or PortalGemmaClassifier(
            max_tokens=portal_max_tokens,
            timeout_seconds=min(
                88.0 if prefer_portal_completion else 75.0, overall),
            deadline_seconds=overall)
        if prefer_portal_completion:
            item = {**item,
                    "title": str(item.get("title", ""))[:200],
                    "body_excerpt": str(item.get("body_excerpt", ""))[:1200]}
        result = clf.classify(
            instructions=(CALIBRATED_INSTRUCTIONS + PORTAL_COMPLETION_SUFFIX
                          if prefer_portal_completion
                          else CALIBRATED_INSTRUCTIONS),
            item=item, repo_slug=repo_slug)
        return RouterVote(
            router="portal-gemma", model=result.model, ok=True,
            category=result.report.category, priority=result.report.priority,
            seconds=round(time.monotonic() - started, 3),
            completion_id=result.completion_id,
            report=result.report.model_dump(),
            attempts=result.attempts,
            status=200,
            request_id=(result.attempts[-1].get("request_id")
                        if result.attempts else None))
    except Exception as exc:
        return RouterVote(
            router="portal-gemma", model="gemma4", ok=False,
            seconds=round(time.monotonic() - started, 3),
            error=f"{type(exc).__name__}: {exc}"[:200],
            attempts=getattr(exc, "attempts", []) or [],
            status=getattr(exc, "status", None),
            request_id=getattr(exc, "request_id", None))


def _provider_vote(router, provider, model, item, repo_slug, classifier=None,
                   timeout_seconds=None) -> RouterVote:
    started = time.monotonic()
    try:
        clf = classifier or GroqClassifier(
            instructions=CALIBRATED_INSTRUCTIONS, provider=provider,
            model=model, max_attempts=1, retry_wait=0,
            timeout=min(75.0, timeout_seconds or 120))
        outcome = clf.classify(item=item, repo_slug=repo_slug)
        completion_id = None
        for attempt in outcome.attempts:
            if isinstance(attempt, dict) and attempt.get("completion_id"):
                completion_id = attempt["completion_id"]
        return RouterVote(
            router=router, model=outcome.model or model, ok=True,
            category=outcome.report.category, priority=outcome.report.priority,
            seconds=round(time.monotonic() - started, 3),
            completion_id=completion_id,
            prompt_tokens=outcome.prompt_tokens,
            completion_tokens=outcome.completion_tokens,
            report=outcome.report.model_dump())
    except Exception as exc:
        return RouterVote(
            router=router, model=model, ok=False,
            seconds=round(time.monotonic() - started, 3),
            error=f"{type(exc).__name__}: {exc}"[:200])


def default_routers(include_portal: bool | None = None) -> list:
    """Router callables in precedence order. Portal joins only with a key."""
    routers = []
    if portal_key_present() if include_portal is None else include_portal:
        routers.append(("portal-gemma", _portal_vote))
    routers.append(("gemini", lambda item, slug: _provider_vote(
        "gemini", "gemini", "gemini-3.5-flash-lite", item, slug)))
    routers.append(("groq", lambda item, slug: _provider_vote(
        "groq", "groq", "openai/gpt-oss-120b", item, slug)))
    return routers


def env_routers(providers=None, env=None, timeout_seconds=None,
                portal_max_tokens=512,
                prefer_portal_completion=False) -> list:
    """Hosted router list: only providers whose env key is configured.

    providers, when given, is an iterable of provider names already
    resolved from the environment by the caller. A provider with no key
    never joins, so a hosted quorum cannot silently fall back to a local
    credential surrogate or fail on a missing key it never had.
    """
    import os

    if providers is None:
        env = os.environ if env is None else env
        providers = [
            name for name in ROUTER_PRECEDENCE
            if str(env.get(PROVIDER_ENV_KEYS[name], "")).strip()
        ]
    wanted = set(providers)
    routers = []
    if "portal-gemma" in wanted:
        routers.append(("portal-gemma", lambda item, slug: _portal_vote(
            item, slug, timeout_seconds=timeout_seconds,
            portal_max_tokens=portal_max_tokens,
            prefer_portal_completion=prefer_portal_completion)))
    if "gemini" in wanted:
        routers.append(("gemini", lambda item, slug: _provider_vote(
            "gemini", "gemini", "gemini-3.5-flash-lite", item, slug,
            timeout_seconds=timeout_seconds)))
    if "groq" in wanted:
        routers.append(("groq", lambda item, slug: _provider_vote(
            "groq", "groq", "openai/gpt-oss-120b", item, slug,
            timeout_seconds=timeout_seconds)))
    return routers


def tally(votes: list[RouterVote]) -> QuorumResult:
    """Pure consensus tally, separated so tests need no network."""
    answered = [v for v in votes if v.ok and v.category]
    if not answered:
        raise NoRouterAnswered(votes)
    counts: dict[str, int] = {}
    for vote in answered:
        counts[vote.category] = counts.get(vote.category, 0) + 1
    top = max(counts.values())
    leaders = [c for c, n in counts.items() if n == top]
    if len(leaders) == 1:
        consensus = leaders[0]
        agreement = ("unanimous" if top == len(answered) and len(answered) > 1
                     else "single" if len(answered) == 1 else "majority")
    else:
        # Tie: highest precedence router among the tied categories wins,
        # and the result says tie-broken instead of pretending consensus.
        consensus = leaders[0]
        for router in ROUTER_PRECEDENCE:
            match = next((v for v in answered
                          if v.router == router and v.category in leaders), None)
            if match:
                consensus = match.category
                break
        agreement = "tie-broken"
    dissent = [v.public() for v in answered if v.category != consensus]
    # The report carried forward follows the same precedence as a tie,
    # regardless of the order votes happened to arrive or be listed in.
    winner = None
    for router in ROUTER_PRECEDENCE:
        winner = next((v for v in answered if v.category == consensus
                       and v.router == router), None)
        if winner is not None:
            break
    if winner is None:
        winner = next(v for v in answered if v.category == consensus)
    return QuorumResult(
        consensus_category=consensus, agreement=agreement,
        confidence=round(top / len(answered), 3), votes=votes,
        dissent=dissent, report=winner.report)


def quorum_classify(item, repo_slug="unknown/unknown", routers=None,
                    deadline_seconds=None, grace_seconds=None) -> QuorumResult:
    """Run every router concurrently and tally. Latency is wall clock.

    Optional deadline bounds wall clock when one router is slow, the
    Portal leg recorded 17 to 64 seconds per item. Votes arriving
    after the deadline are recorded as deadline exceeded failures,
    never dropped silently, and agreement is stated from answered
    votes only. No deadline keeps the original wait for all behaviour.
    """
    routers = routers if routers is not None else default_routers()
    if not routers:
        raise RuntimeError("no router answered: no routers configured")
    started = time.monotonic()

    def run_router(name, fn):
        # A router that raises instead of returning a failed vote is
        # still just a failed router: it must not fail the quorum
        # while another router answered.
        try:
            vote = fn(item, repo_slug)
        except Exception as exc:
            return RouterVote(
                router=name, model="", ok=False,
                seconds=round(time.monotonic() - started, 3),
                error=f"{type(exc).__name__}: {exc}"[:200])
        if not isinstance(vote, RouterVote):
            return RouterVote(
                router=name, model="", ok=False,
                seconds=round(time.monotonic() - started, 3),
                error=f"router returned {type(vote).__name__}, not a vote")
        return vote

    # Daemon router threads plus a result queue: a hanging router
    # cannot hold the response or a concurrency slot past deadline.
    results = queue.Queue()

    def worker(name, fn):
        results.put((name, run_router(name, fn)))

    for name, fn in routers:
        threading.Thread(
            target=worker, args=(name, fn), daemon=True,
            name=f"repositter-quorum-{name}").start()
    votes_by_name = {}
    if deadline_seconds is None:
        while len(votes_by_name) < len(routers):
            name, vote = results.get()
            votes_by_name[name] = vote
    else:
        deadline_at = started + max(0.0, float(deadline_seconds))
        grace_at = None
        while len(votes_by_name) < len(routers):
            now = time.monotonic()
            if grace_at is not None and now >= grace_at:
                break
            remaining = deadline_at - now
            if grace_at is not None:
                remaining = min(remaining, grace_at - now)
            if remaining <= 0:
                break
            try:
                name, vote = results.get(timeout=remaining)
            except queue.Empty:
                break
            votes_by_name[name] = vote
            if (grace_seconds is not None and grace_at is None
                    and vote.ok and vote.category):
                grace_at = time.monotonic() + max(0.0, float(grace_seconds))
    votes = []
    for name, _fn in routers:
        vote = votes_by_name.get(name)
        if vote is None:
            vote = RouterVote(
                router=name, model="", ok=False,
                seconds=round(time.monotonic() - started, 3),
                error=(f"grace exceeded after first answered vote; "
                       f"vote not counted, not success or dissent"
                       if grace_seconds is not None and any(
                           v.ok and v.category
                           for v in votes_by_name.values())
                       else f"deadline exceeded after "
                       f"{deadline_seconds}s; vote not counted"))
        votes.append(vote)
    result = tally(votes)
    result.seconds = round(time.monotonic() - started, 3)
    return result
