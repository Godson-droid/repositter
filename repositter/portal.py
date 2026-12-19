"""Cortensor Portal Gemma classify route for RepoSitter.

The classify stage can run on Cortensor's own Portal gateway instead
of the Groq relay: model alias ``gemma4``, key from the
``CORTENSOR_API_KEY`` environment variable only (never a file, never
logged, never in an artifact). Finding F21 measured the reasoning
floor live: max_tokens 128 returned HTTP 200 with empty content and
finish_reason ``length``, while 512 returned usable JSON. This route
therefore floors max_tokens at 512, starts at 512, and retries once
at 1024 when the reply is empty or unparseable. Capacity answers
(429/503, also measured in F21) and transport timeouts retry once at
the same 512 budget inside the caller deadline, with every attempt
preserved; a second failure raises PortalClassifyError so the
orchestrator falls back instead of failing the run. Recorded Portal
legs took 17 to 64 seconds, so hosted callers allow a 75 second
per attempt cap inside a longer overall deadline rather than cutting
the primary route at 60 seconds.
"""

from __future__ import annotations

import json
import os
import time
from email.utils import parsedate_to_datetime
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .schemas import TriageReport

ENV_KEY = "CORTENSOR_API_KEY"
ENV_BASE_URL = "CORTENSOR_BASE_URL"
DEFAULT_BASE_URL = "https://api.cortensor.app"
MODEL_ALIAS = "gemma4"
MIN_MAX_TOKENS = 512
RETRY_MAX_TOKENS = 1024
LABEL_VOCABULARY = {
    "bug", "enhancement", "question", "documentation", "needs info",
    "good first issue", "help wanted", "duplicate", "wontfix",
}
CATEGORY_LABEL = {
    "bug": "bug", "feature": "enhancement",
    "question": "question", "docs": "documentation",
}


class PortalClassifyError(RuntimeError):
    """Portal classify failed in a way the fallback route should absorb."""

    def __init__(self, message: str, *, status: int | None = None,
                 request_id: str | None = None, attempts: list | None = None,
                 attempt: dict | None = None):
        super().__init__(message)
        self.status = status
        self.request_id = request_id
        self.attempts = attempts or []
        # The single detailed attempt that raised, so classify can
        # preserve status, request id and error code across a retry.
        self.attempt = attempt


@dataclass
class PortalResult:
    report: TriageReport
    attempts: list[dict] = field(default_factory=list)
    completion_id: str | None = None
    model: str = MODEL_ALIAS
    seconds: float = 0.0


def portal_key_present(env: dict | None = None) -> bool:
    env = os.environ if env is None else env
    return bool(str(env.get(ENV_KEY, "")).strip())


def _extract_json_object(text: str) -> dict | None:
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        escaped = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        parsed = json.loads(text[start:idx + 1])
                    except Exception:
                        break
                    return parsed if isinstance(parsed, dict) else None
        start = text.find("{", start + 1)
    return None


def _content_of(payload: dict) -> tuple[str, str | None]:
    if not isinstance(payload, dict):
        return "", None
    choices = payload.get("choices") or []
    if not isinstance(choices, list) or not choices \
            or not isinstance(choices[0], dict):
        return "", None
    message = choices[0].get("message") or {}
    if not isinstance(message, dict):
        return "", choices[0].get("finish_reason")
    content = message.get("content")
    if isinstance(content, list):  # some gateways return content parts
        content = "".join(
            part.get("text") for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    if not isinstance(content, str):
        content = ""
    return content, choices[0].get("finish_reason")


def _validate_report(parsed: dict, item: dict) -> TriageReport:
    """Restamp identity from the fetch and enforce the label vocabulary.

    Identity fields are facts the orchestrator owns (F5 salvage rule).
    Labels outside the rubric vocabulary are dropped (F12 drift), and
    the category label is guaranteed present when one exists.
    """
    parsed = dict(parsed)
    parsed["item_number"] = item["number"]
    parsed["item_kind"] = item["kind"]
    parsed["title"] = item["title"]
    raw_labels = parsed.get("suggested_labels") or []
    if isinstance(raw_labels, str):
        raw_labels = [raw_labels]
    labels = []
    for label in raw_labels if isinstance(raw_labels, list) else []:
        # Normalise case and spacing drift (" Bug ", "needs-info")
        # onto the vocabulary instead of dropping a usable label;
        # anything still outside it is dropped, duplicates once.
        normalised = str(label).strip().lower().replace("-", " ").replace("_", " ")
        normalised = " ".join(normalised.split())
        if normalised in LABEL_VOCABULARY and normalised not in labels:
            labels.append(normalised)
    head = CATEGORY_LABEL.get(str(parsed.get("category", "")))
    if head and head not in labels:
        labels.insert(0, head)
    parsed["suggested_labels"] = labels or ([head] if head else ["needs info"])
    return TriageReport.model_validate(parsed)



def _retry_after_seconds(headers) -> float | None:
    """Parse a numeric or HTTP date Retry-After header, bounded.

    Capacity responses are evidence, not a reason to hammer the gateway.
    The caller still applies its overall deadline before sleeping.
    """
    if not headers:
        return None
    raw = None
    try:
        raw = headers.get("Retry-After") or headers.get("retry-after")
    except Exception:
        raw = None
    if raw is None:
        return None
    try:
        return max(0.0, min(60.0, float(str(raw).strip())))
    except (TypeError, ValueError):
        pass
    try:
        when = parsedate_to_datetime(str(raw))
        if when is None:
            return None
        return max(0.0, min(60.0, when.timestamp() - time.time()))
    except Exception:
        return None


class PortalGemmaClassifier:
    """One-item classifier against the Portal chat completions route."""

    def __init__(self, *, api_key: str | None = None, base_url: str | None = None,
                 max_tokens: int = MIN_MAX_TOKENS, opener=None,
                 timeout_seconds: float = 180.0, sleep=time.sleep,
                 deadline_seconds: float | None = None):
        self.api_key = (api_key if api_key is not None
                        else os.environ.get(ENV_KEY, "")).strip()
        self.base_url = (base_url or os.environ.get(ENV_BASE_URL)
                         or DEFAULT_BASE_URL).rstrip("/")
        # F21 floor: below 512 the reasoning spend can starve content.
        self.max_tokens = max(MIN_MAX_TOKENS, int(max_tokens))
        self.opener = opener or urllib.request.urlopen
        self.timeout_seconds = timeout_seconds
        self.sleep = sleep
        # Overall bound across the 512 then 1024 attempts, so a hosted
        # caller deadline cannot be doubled by the empty reasoning retry.
        self.deadline_seconds = deadline_seconds
        self._deadline_at = None

    def _post(self, prompt: str, max_tokens: int) -> tuple[dict, dict]:
        body = json.dumps({
            "model": MODEL_ALIAS,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.2,
        }).encode()
        request = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "RepoSitter portal-classify",
            },
            method="POST",
        )
        attempt = {"max_tokens": max_tokens, "model": MODEL_ALIAS}
        attempt_started = time.monotonic()
        timeout = self.timeout_seconds
        if self._deadline_at is not None:
            timeout = min(timeout, self._deadline_at - time.time())
            if timeout <= 0:
                attempt["status"] = None
                attempt["error_code"] = "deadline_exceeded"
                raise PortalClassifyError(
                    "Portal classify deadline exceeded before attempt",
                    attempt=attempt)
        try:
            with self.opener(request, timeout=max(0.1, timeout)) as resp:
                raw_body = resp.read()
                attempt["status"] = getattr(resp, "status", 200)
                headers = getattr(resp, "headers", None) or {}
                attempt["request_id"] = headers.get("x-request-id")
                attempt["retry_after_seconds"] = _retry_after_seconds(headers)
                try:
                    payload = json.loads(raw_body.decode() or "{}")
                except (ValueError, UnicodeDecodeError):
                    # A 200 with an unusable body is invalid output,
                    # not transport failure: classify retries it once
                    # at the raised budget like empty content.
                    payload = {}
                    attempt["error_code"] = "invalid_json_body"
        except urllib.error.HTTPError as exc:
            try:
                raw = exc.read().decode(errors="replace")
            except Exception:
                raw = ""
            attempt["status"] = exc.code
            attempt["request_id"] = (exc.headers or {}).get("x-request-id")
            attempt["retry_after_seconds"] = _retry_after_seconds(exc.headers)
            attempt["seconds"] = round(time.monotonic() - attempt_started, 3)
            try:
                err = (json.loads(raw).get("error") or {})
                attempt["error_code"] = str(err.get("code", ""))[:80] or None
            except Exception:
                attempt["error_code"] = None
            raise PortalClassifyError(
                f"Portal classify HTTP {exc.code}",
                status=exc.code, request_id=attempt["request_id"],
                attempt=attempt,
            ) from None
        except PortalClassifyError:
            raise
        except Exception as exc:  # network, timeout, bad JSON: fallback absorbs
            attempt["status"] = None
            # urllib surfaces a socket timeout as TimeoutError or as
            # URLError wrapping one; name it plainly so the retry
            # rule and the judge facing attempt record agree.
            reason = getattr(exc, "reason", exc)
            timed_out = isinstance(reason, TimeoutError) or (
                "timed out" in str(reason).lower())
            attempt["error_code"] = ("timeout" if timed_out
                                     else type(exc).__name__)
            attempt["seconds"] = round(time.monotonic() - attempt_started, 3)
            raise PortalClassifyError(
                f"Portal classify transport failure: {attempt['error_code']}",
                attempt=attempt,
            ) from None
        if not isinstance(payload, dict):
            # A gateway answering 200 with a non-object body is
            # invalid output: retry once at the raised budget, then
            # the fallback absorbs it. Never a crash.
            payload = {}
            attempt["error_code"] = "non_object_json_body"
        attempt["completion_id"] = payload.get("id")
        attempt["seconds"] = round(time.monotonic() - attempt_started, 3)
        return payload, attempt

    def classify(self, *, instructions: str, item: dict, repo_slug: str) -> PortalResult:
        if not self.api_key:
            raise PortalClassifyError(f"{ENV_KEY} is not set")
        prompt = (
            f"{instructions}\n\nClassify this {item['kind']} from {repo_slug}.\n"
            f"Number: {item['number']}\nTitle: {item['title']}\n"
            f"Author: {item.get('author', '')}\nCreated: {item.get('created_at', '')}\n"
            f"Current labels: {item.get('labels', [])}\n"
            f"Comments: {item.get('comments', 0)}\n"
            f"Body:\n{item.get('body_excerpt', '')}"
        )
        started = time.time()
        self._deadline_at = (started + self.deadline_seconds
                             if self.deadline_seconds else None)
        attempts: list[dict] = []
        # One transient retry (429/503/timeout, same budget) and one
        # empty reasoning retry (1024) may each fire once, bounded by
        # the caller deadline and a three attempt ceiling.
        queue = [self.max_tokens]
        transient_retried = False
        budget_raised = self.max_tokens >= RETRY_MAX_TOKENS
        last_error: PortalClassifyError | None = None
        while queue and len(attempts) < 3:
            budget = queue.pop(0)
            try:
                payload, attempt = self._post(prompt, budget)
            except PortalClassifyError as exc:
                attempt = exc.attempt or {
                    "max_tokens": budget, "model": MODEL_ALIAS,
                    "status": exc.status, "request_id": exc.request_id}
                attempts.append(attempt)
                exc.attempts = attempts
                transient = exc.status in (429, 503) or (
                    attempt.get("error_code") == "timeout")
                remaining = (self._deadline_at - time.time()
                             if self._deadline_at is not None else None)
                retry_after = attempt.get("retry_after_seconds")
                retry_wait = 2.0
                if isinstance(retry_after, (int, float)):
                    retry_wait = max(2.0, float(retry_after))
                if (transient and not transient_retried
                        and len(attempts) < 3
                        and (remaining is None
                             or remaining > retry_wait + 25.0)):
                    transient_retried = True
                    attempt["transient_retry"] = True
                    attempt["retry_wait_seconds"] = round(retry_wait, 3)
                    self.sleep(retry_wait)
                    queue.insert(0, budget)
                    last_error = exc
                    continue
                if transient and isinstance(retry_after, (int, float)):
                    attempt["retry_skipped_reason"] = (
                        "Retry-After leaves less than 25 seconds of "
                        "useful Portal budget inside the caller deadline")
                raise
            content, finish_reason = _content_of(payload)
            attempt["finish_reason"] = finish_reason
            attempt["content_chars"] = len(content)
            attempts.append(attempt)
            parsed = _extract_json_object(content) if content.strip() else None
            if parsed is not None:
                try:
                    report = _validate_report(parsed, item)
                except Exception as exc:
                    last_error = PortalClassifyError(
                        f"Portal reply failed TriageReport validation: {type(exc).__name__}",
                        attempts=attempts)
                    if not budget_raised and len(attempts) < 3:
                        budget_raised = True
                        queue.append(RETRY_MAX_TOKENS)
                    continue
                return PortalResult(
                    report=report, attempts=attempts,
                    completion_id=payload.get("id"),
                    seconds=round(time.time() - started, 2),
                )
            # Empty content with finish_reason length is the F21
            # reasoning-starved shape: raise the budget once.
            last_error = PortalClassifyError(
                "Portal reply had no usable JSON "
                f"(finish_reason={finish_reason}, content_chars={len(content)})",
                attempts=attempts)
            remaining = (self._deadline_at - time.time()
                         if self._deadline_at is not None else None)
            if (not budget_raised and len(attempts) < 3
                    and (remaining is None or remaining >= 30.0)):
                budget_raised = True
                queue.append(RETRY_MAX_TOKENS)
            elif not budget_raised:
                attempt["retry_skipped_reason"] = (
                    "empty reasoning retry needs at least 30 seconds "
                    "of caller deadline remaining")
        assert last_error is not None
        raise last_error
