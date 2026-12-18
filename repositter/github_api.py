"""Minimal GitHub REST client for RepoSitter.

Reads are public data. Authentication routes, in order:

1. ``GITHUB_TOKEN`` from the environment, when set. This is the
   judge reproducible own token route: the operator supplies a token
   scoped to their own scratch repository (a fine grained token with
   Issues read and write on that one repository is enough), and the
   value is read from the environment only, never printed, logged or
   written to an artifact. An explicit environment token wins over the
   local surrogate so a stale registered credential cannot shadow a
   fresh own token (the 2026-12-18 real write attempt failed exactly
   that way: the surrogate credential returned 401 Bad credentials).
2. The registered custom.github connection through the local dynamic
   credential surrogate, so that token never appears in this process
   as a readable value.
3. Unauthenticated requests (public data only, low rate limits), used
   only as a read fallback when an authenticated GET is rejected.

Writes go through the same path and are only ever invoked by the
approval gated tool or by the scratch repo setup script. Authenticated
preflight reads (``whoami``, ``auth_preflight``) never fall back to
unauthenticated: a rejected credential must fail loudly before any
model call, not be masked by a public read succeeding.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
try:  # the surrogate mechanism exists in the local credential store; outside it, fall back
    from dynamic_credentials import add_surrogate_to_request
except Exception:  # pragma: no cover
    add_surrogate_to_request = None  # type: ignore[assignment]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object) -> None:
        raise RuntimeError("redirect refused, verify the endpoint")


_OPENER = urllib.request.build_opener(_NoRedirect())


def _seg(value: object) -> str:
    """Quote one URL path segment. Owner, repo and issue number are
    caller supplied; unquoted, a value like ../../user would walk the
    authenticated request to a different API endpoint."""
    return urllib.parse.quote(str(value), safe="")


def _repo_path(owner: str, repo: str) -> str:
    return f"/repos/{_seg(owner)}/{_seg(repo)}"


def _safe_payload(payload: object) -> object:
    """Trim an error payload to fields safe to record in artifacts."""
    if isinstance(payload, dict):
        keep = {}
        for key in ("message", "documentation_url", "status"):
            if key in payload:
                keep[key] = str(payload[key])[:300]
        if isinstance(payload.get("errors"), list):
            keep["errors"] = [str(item)[:200] for item in payload["errors"][:5]]
        return keep or {"message": "unrecognised error payload"}
    if payload is None:
        return None
    return {"message": str(payload)[:300]}


class GitHubAPIError(RuntimeError):
    """A GitHub API call failed; carries the HTTP status and the
    sanitised error payload so callers can record exactly what the
    upstream said instead of inferring it after the fact."""

    def __init__(self, operation: str, status: int, payload: object):
        self.operation = operation
        self.status = status
        self.payload = _safe_payload(payload)
        message = ""
        if isinstance(self.payload, dict):
            message = str(self.payload.get("message", ""))
        super().__init__(f"{operation} failed: HTTP {status} {message}".strip())

    def as_dict(self) -> dict:
        return {
            "operation": self.operation,
            "http_status": self.status,
            "payload": self.payload,
            "message": str(self),
        }


def credential_source() -> str:
    """Which credential route a request would use. Presence only;
    the value itself is never returned or recorded."""
    if os.environ.get("GITHUB_TOKEN"):
        return "GITHUB_TOKEN environment (own token)"
    if add_surrogate_to_request is not None:
        return "custom.github surrogate"
    return "none (unauthenticated)"


def _request(
    method: str,
    path: str,
    body: dict | None = None,
    auth: bool = True,
    fallback_unauth: bool = True,
) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(API + path, data=data, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    request.add_header("User-Agent", "repositter")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    if auth:
        token = os.environ.get("GITHUB_TOKEN", "")
        if token:
            # Explicit own token wins over the surrogate (see module
            # docstring: a stale surrogate must not shadow it).
            request.add_header("Authorization", f"Bearer {token}")
        elif add_surrogate_to_request is not None:
            try:
                add_surrogate_to_request(request, "custom.github", allowed_hosts=["api.github.com"])
            except Exception:
                pass  # unauthenticated; preflight will fail loudly if it matters
    try:
        with _OPENER.open(request, timeout=60) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            payload: object = json.loads(raw) if raw else None
        except Exception:
            payload = {"raw": raw[:400].decode("utf-8", "replace")}
        if exc.code == 401 and auth and method == "GET" and fallback_unauth:
            # Stale or revoked credential (seen live 2026-12-16 and
            # 2026-12-18: custom.github returned 401 Bad credentials).
            # Ordinary reads are public data, so retry once
            # unauthenticated instead of failing the scan. Writes and
            # preflight reads never fall back: fallback_unauth=False
            # there, so a dead credential is reported, not masked.
            return _request(method, path, body, auth=False)
        return exc.code, payload


def whoami() -> dict:
    """Authenticated identity check. Never falls back: a 401 here is
    the answer, recorded as such, not a public read in disguise."""
    status, payload = _request("GET", "/user", fallback_unauth=False)
    if status != 200 or not isinstance(payload, dict) or not payload.get("login"):
        raise GitHubAPIError("whoami GET /user", status, payload)
    return {"login": payload["login"], "id": payload.get("id")}


def auth_preflight(owner: str, repo: str) -> dict:
    """Prove, before any model call, that the credential in use can
    write to owner/repo and belongs to that owner.

    The login must equal the repo owner: the real write proof is an
    own repo proof by construction, so a token for some other account
    (or a collaborator token) is refused here even if it could write.
    Returns a record safe to store in artifacts (no credential value).
    Raises GitHubAPIError with the upstream status and message.
    """
    identity = whoami()
    status, payload = _request("GET", f"{_repo_path(owner, repo)}", fallback_unauth=False)
    if status != 200 or not isinstance(payload, dict):
        raise GitHubAPIError(f"auth_preflight GET /repos/{owner}/{repo}", status, payload)
    permissions = payload.get("permissions") or {}
    record = {
        "credential_source": credential_source(),
        "login": identity["login"],
        "repo": f"{owner}/{repo}",
        "permissions": {
            key: bool(permissions.get(key)) for key in ("admin", "maintain", "push", "triage", "pull")
        },
        "login_is_owner": identity["login"].lower() == owner.lower(),
        "can_write": bool(permissions.get("push") or permissions.get("admin")),
    }
    if not record["login_is_owner"]:
        raise GitHubAPIError(
            "auth_preflight owner check", 403,
            {"message": f"credential login {identity['login']!r} is not repo owner {owner!r}; "
                        "the real write proof only ever writes to the token owner's own repo"},
        )
    if not record["can_write"]:
        raise GitHubAPIError(
            "auth_preflight permission check", 403,
            {"message": f"credential for {identity['login']!r} has no push permission on "
                        f"{owner}/{repo}; permissions={record['permissions']}"},
        )
    record["ok"] = True
    return record


def get_repo(owner: str, repo: str) -> dict:
    status, payload = _request("GET", f"{_repo_path(owner, repo)}")
    if status != 200 or not isinstance(payload, dict):
        raise RuntimeError(f"get_repo {owner}/{repo} failed: {status} {payload}")
    return payload


def list_open_items(owner: str, repo: str, limit: int = 25) -> list[dict]:
    """Open issues and PRs, newest first, normalized for triage."""
    status, payload = _request(
        "GET", f"{_repo_path(owner, repo)}/issues?state=open&per_page=100&sort=created&direction=desc"
    )
    if status != 200 or not isinstance(payload, list):
        raise RuntimeError(f"list_open_items {owner}/{repo} failed: {status} {payload}")
    items: list[dict] = []
    for raw in payload[:limit]:
        body = (raw.get("body") or "").strip()
        items.append(
            {
                "number": raw["number"],
                "kind": "pull_request" if "pull_request" in raw else "issue",
                "title": raw["title"],
                "body_excerpt": body[:1200],
                "labels": [label["name"] for label in raw.get("labels", [])],
                "author": (raw.get("user") or {}).get("login", ""),
                "created_at": raw.get("created_at", ""),
                "comments": raw.get("comments", 0),
                "url": raw.get("html_url", ""),
            }
        )
    return items


def list_closed_items(owner: str, repo: str, limit: int = 100) -> list[dict]:
    """Closed issues with their labels, for building a disjoint
    maintainer history profile. Read only; pull requests excluded."""
    status, payload = _request(
        "GET", f"/repos/{owner}/{repo}/issues?state=closed&per_page=100&sort=created&direction=desc"
    )
    if status != 200 or not isinstance(payload, list):
        raise GitHubAPIError(f"list_closed_items {owner}/{repo}", status, payload)
    items = []
    for raw in payload:
        if "pull_request" in raw:
            continue
        items.append({
            "number": raw["number"],
            "title": raw["title"],
            "body_excerpt": (raw.get("body") or "").strip()[:1200],
            "labels": [label["name"] for label in raw.get("labels", [])],
        })
        if len(items) >= limit:
            break
    return items


# --- writes (approval-gated tool and scratch setup only) ---


def create_issue(owner: str, repo: str, title: str, body: str) -> dict:
    status, payload = _request("POST", f"{_repo_path(owner, repo)}/issues", {"title": title, "body": body})
    if status not in (200, 201) or not isinstance(payload, dict):
        raise GitHubAPIError("create_issue", status, payload)
    return payload


def create_label(owner: str, repo: str, name: str, color: str = "ededed") -> int:
    status, _ = _request("POST", f"{_repo_path(owner, repo)}/labels", {"name": name, "color": color})
    return status  # 201 created, 422 already exists


def add_labels(owner: str, repo: str, number: int, labels: list[str]) -> dict:
    status, payload = _request("POST", f"{_repo_path(owner, repo)}/issues/{_seg(number)}/labels", {"labels": labels})
    if status not in (200, 201):
        raise GitHubAPIError("add_labels", status, payload)
    return payload  # type: ignore[return-value]


def add_comment(owner: str, repo: str, number: int, body: str) -> dict:
    status, payload = _request("POST", f"{_repo_path(owner, repo)}/issues/{_seg(number)}/comments", {"body": body})
    if status not in (200, 201) or not isinstance(payload, dict):
        raise GitHubAPIError("add_comment", status, payload)
    return payload


def get_issue(owner: str, repo: str, number: int) -> dict:
    status, payload = _request("GET", f"{_repo_path(owner, repo)}/issues/{_seg(number)}")
    if status != 200 or not isinstance(payload, dict):
        raise RuntimeError(f"get_issue failed: {status} {payload}")
    return payload


def remove_label(owner: str, repo: str, number: int, label: str) -> dict:
    """Remove one label. Rollback only; never exposed as an agent tool."""
    quoted = urllib.parse.quote(label, safe="")
    status, payload = _request(
        "DELETE", f"{_repo_path(owner, repo)}/issues/{_seg(number)}/labels/{quoted}"
    )
    if status not in (200, 204):
        raise GitHubAPIError("remove_label", status, payload)
    return payload if isinstance(payload, dict) else {"labels": payload}
