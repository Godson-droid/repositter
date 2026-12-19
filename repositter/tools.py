"""Custom OpenMinion tools for RepoSitter.

`fetch_open_items` is read-only. `propose_github_write` is declared
dangerous, which puts it behind the runtime action policy: with the
project policy (default require_confirm) the run pauses for a human
decision before this function is ever invoked.
"""

from __future__ import annotations

import copy
import json

from openminion import tool

from . import github_api

_STATE: dict = {"owner": "", "repo": "", "items": []}


def configure(owner: str, repo: str) -> None:
    _STATE["owner"] = str(owner).strip()
    _STATE["repo"] = str(repo).strip()


def last_fetch() -> list[dict]:
    """Items from the most recent fetch, with full body excerpts.

    A deep copy: callers annotating an item must not mutate the
    cache the orchestrator compares against memory.
    """
    return copy.deepcopy(_STATE["items"])


@tool(min_scope="READ_ONLY", idempotent=True)
def fetch_open_items(limit: int = 25) -> str:
    """Fetch the open issues and pull requests of the configured GitHub repo.

    Returns a compact JSON list with number, kind (issue or pull_request),
    title, current labels, author, creation date and comment count for each
    open item, newest first.
    """
    # Clamp into the API page size: a negative limit would slice
    # items off the end of the fetch instead of bounding it.
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 25
    limit = max(1, min(100, limit))
    items = github_api.list_open_items(_STATE["owner"], _STATE["repo"], limit=limit)
    _STATE["items"] = items
    compact = [
        {
            "number": it["number"],
            "kind": it["kind"],
            "title": it["title"][:100],
            "labels": it["labels"],
            "author": it["author"],
            "created_at": it["created_at"],
            "comments": it["comments"],
        }
        for it in items
    ]
    return json.dumps({"repo": f"{_STATE['owner']}/{_STATE['repo']}", "count": len(compact), "items": compact})


@tool(dangerous=True)
def propose_github_write(item_number: int, action: str, label: str = "", comment: str = "") -> str:
    """Apply one write to the configured GitHub repo. DANGEROUS: human approval required.

    action "add_label" applies `label` to the issue or PR `item_number`.
    action "post_comment" posts `comment` on the issue or PR `item_number`.
    Only call this when a human is expected to approve the exact write.
    """
    owner, repo = _STATE["owner"], _STATE["repo"]
    if not owner or not repo:
        return "error: no repository configured"
    if isinstance(item_number, bool) or not isinstance(item_number, int) \
            or item_number <= 0:
        return "error: item_number must be a positive integer"
    label = str(label or "").strip()
    comment = str(comment or "").strip()
    try:
        if action == "add_label":
            if not label or len(label) > 50 \
                    or any(ch in label for ch in "\r\n"):
                return "error: add_label needs one label name"
            applied = github_api.add_labels(owner, repo, item_number, [label])
            # Read back the write result, never claim success on
            # absence of an exception: the labels endpoint returns
            # the issue label list, and a silent no op (empty or
            # label free payload) must surface as an error string.
            names = [entry.get("name") if isinstance(entry, dict) else entry
                     for entry in applied] if isinstance(applied, list) else []
            if label not in names:
                return (f"error: add_label not verified in write response "
                        f"for {owner}/{repo}#{item_number}: label '{label}' "
                        f"absent from returned labels {names!r}")
            return f"applied label '{label}' to {owner}/{repo}#{item_number}"
        if action == "post_comment":
            if not comment:
                return "error: post_comment needs a comment"
            created = github_api.add_comment(owner, repo, item_number, comment)
            if not isinstance(created, dict) or not (
                    created.get("html_url") or created.get("id")):
                return (f"error: post_comment not verified in write response "
                        f"for {owner}/{repo}#{item_number}: no comment id or url returned")
            return f"posted comment on {owner}/{repo}#{item_number}: {created.get('html_url', '')}"
    except github_api.GitHubAPIError as exc:
        # Return the upstream failure as the tool result instead of
        # raising into the runtime. On SDK 0.1.27 a raised tool error
        # was swallowed (tool_errors 1, tool_no_success) and the run
        # ended by re-emitting the policy confirmation prompt, so the
        # 401 behind the 2026-12-18 real write attempt was nowhere in
        # the artifacts. A structured error string is captured in the
        # resumed text and cannot be mistaken for success.
        return f"error: {action} failed http_status={exc.status} {exc}"
    return f"error: unknown action {action!r}"
