"""Guarded real GitHub write proof on Godson's own scratch repo.

Default mode is a dry run: it prints the exact plan and touches no
network. Execution requires --execute-real-write plus an exact
confirmation string naming owner, repo, issue and label, and then a
second exact approval typed at the policy hold itself. The only real
write this process can make is one add_labels call for the approved
tuple; every other write entry point and every other non GET request
is blocked by sentinels. Rollback is a separate confirmed mode that
removes the one label and reads the issue back.

Nothing here runs without Godson's explicit approval of the exact
tuple. See docs/REAL_WRITE_PROOF_PLAN.md.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import sys
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

for _key in ("NO_PROXY", "no_proxy"):
    if _key in os.environ:
        os.environ[_key] = "127.0.0.1,localhost"

OWNER = "Godson-droid"
REPO = "repositter-scratch"
ALLOWED_LABELS = {"bug", "enhancement", "question", "documentation"}
RUN_DIR = PROJECT_DIR / "runs" / "run-0127-real-write-proof"


def confirm_string(issue: int, label: str) -> str:
    return f"APPROVE {OWNER}/{REPO}#{issue} label {label}"


def rollback_string(issue: int, label: str) -> str:
    return f"ROLLBACK {OWNER}/{REPO}#{issue} label {label}"


def validate_target(issue: int, label: str) -> None:
    if issue <= 0:
        raise SystemExit("issue must be a positive integer")
    if label not in ALLOWED_LABELS:
        raise SystemExit(f"label must be one of {sorted(ALLOWED_LABELS)}")


def plan(issue: int, label: str) -> dict:
    return {
        "mode": "dry-run",
        "target": f"{OWNER}/{REPO}#{issue}",
        "label": label,
        "only_write": f"POST /repos/{OWNER}/{REPO}/issues/{issue}/labels "
        f'{{"labels": ["{label}"]}} exactly once, after the hold',
        "approval_at_hold": confirm_string(issue, label),
        "rollback": rollback_string(issue, label),
        "network_touched": False,
    }


def execute(issue: int, label: str, provider: str, model: str) -> int:
    from openminion.api.runtime import APIRuntime

    from repositter import github_api, tools as triage_tools, triage
    from repositter.relay import start_relay
    from repositter.schemas import TriageReport

    sdk_version = importlib.metadata.version("openminion")
    if sdk_version != "0.1.27":
        raise SystemExit(f"expected openminion 0.1.27, found {sdk_version}")

    # Preflight readback: issue open, target label absent.
    before = github_api.get_issue(OWNER, REPO, issue)
    labels_before = [lbl["name"] for lbl in before.get("labels", [])]
    if before.get("state") != "open":
        raise SystemExit(f"issue #{issue} is not open; aborting before any write")
    if label in labels_before:
        raise SystemExit(f"label {label!r} already present; pick another tuple")

    real_add_labels = github_api.add_labels
    real_request = github_api._request
    write_calls: list[dict] = []
    blocked_calls: list[str] = []
    labels_path = f"/repos/{OWNER}/{REPO}/issues/{issue}/labels"

    def guarded_add_labels(owner, repo, number, labels):
        if (owner, repo, number, list(labels)) != (OWNER, REPO, issue, [label]):
            blocked_calls.append(f"add_labels {owner}/{repo}#{number} {labels}")
            raise AssertionError("write outside approved tuple blocked")
        if write_calls:
            blocked_calls.append("second add_labels")
            raise AssertionError("second write blocked; exactly one allowed")
        write_calls.append({"owner": owner, "repo": repo, "number": number, "labels": [label]})
        return real_add_labels(owner, repo, number, labels)

    def blocked(name):
        def _raise(*args, **kwargs):
            blocked_calls.append(name)
            raise AssertionError(f"{name} blocked during real write proof")
        return _raise

    def guarded_request(method, path, body=None, auth=True):
        if method == "GET":
            return real_request(method, path, body, auth=auth)
        if method == "POST" and path == labels_path and body == {"labels": [label]}:
            return real_request(method, path, body, auth=auth)
        blocked_calls.append(f"{method} {path}")
        raise AssertionError(f"request outside approved tuple blocked: {method} {path}")

    github_api.add_labels = guarded_add_labels
    github_api.add_comment = blocked("add_comment")
    github_api.create_issue = blocked("create_issue")
    github_api.create_label = blocked("create_label")
    github_api.remove_label = blocked("remove_label")
    github_api._request = guarded_request

    cfg = triage.ProjectConfig(owner=OWNER, repo=REPO, provider=provider, model=model)
    triage_tools.configure(OWNER, REPO)
    report = TriageReport(
        item_number=issue,
        item_kind="issue",
        title=str(before.get("title", ""))[:200],
        category="docs" if label == "documentation" else "other",
        priority="low",
        summary="Real write proof on the operator scratch repo. One label, approval held.",
        suggested_labels=[label],
        suggested_next_action="Hold at the policy gate, then resume only on exact approval.",
    )

    def approve_at_hold(held: dict) -> bool:
        # Readback at the gate: nothing written yet.
        at_hold = github_api.get_issue(OWNER, REPO, issue)
        labels_at_hold = [lbl["name"] for lbl in at_hold.get("labels", [])]
        print(json.dumps({
            "held": held.get("respond_kind"),
            "write_calls_at_hold": len(write_calls),
            "labels_at_hold": labels_at_hold,
            "target_label_present_at_hold": label in labels_at_hold,
        }, indent=2))
        if write_calls or label in labels_at_hold:
            print("ABORT: write state at hold is not clean")
            return False
        typed = input(f"Type exactly: {confirm_string(issue, label)}\n> ")
        return typed.strip() == confirm_string(issue, label)

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    relay_server, relay_state = start_relay(
        cfg.relay_port, PROJECT_DIR / "runs" / "relay.log", provider=cfg.provider
    )
    runtime = APIRuntime.from_config_path(
        str(PROJECT_DIR / ".openminion" / "agents.json"), logging_mode="interactive"
    )
    started = time.time()
    try:
        propose = triage._propose_write(
            cfg, runtime, RUN_DIR, [report],
            "repositter-real-write-proof-0127",
            approve_write=approve_at_hold,
            on_held=lambda held: {
                "write_calls_at_hold": len(write_calls),
                "respond_kind": held["respond_kind"],
            },
        )
    finally:
        try:
            runtime.close()
        except Exception:
            pass
        relay_server.shutdown()
        github_api._request = real_request

    after = github_api.get_issue(OWNER, REPO, issue)
    labels_after = [lbl["name"] for lbl in after.get("labels", [])]
    summary = {
        "sdk_version": sdk_version,
        "provider": provider,
        "model": model,
        "target": f"{OWNER}/{REPO}#{issue}",
        "issue_url": after.get("html_url", ""),
        "label": label,
        "labels_before": labels_before,
        "propose": propose,
        "write_calls": write_calls,
        "blocked_calls": blocked_calls,
        "labels_after": labels_after,
        "label_landed": label in labels_after,
        "relay_requests": relay_state.count,
        "seconds": round(time.time() - started, 1),
        "rollback": rollback_string(issue, label),
    }
    summary["ok"] = bool(
        propose.get("ok") and propose.get("held") and propose.get("approved")
        and summary["label_landed"] and len(write_calls) == 1
        and (propose.get("on_held") or {}).get("write_calls_at_hold") == 0
    )
    (RUN_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if summary["ok"] else 1


def rollback(issue: int, label: str) -> int:
    from repositter import github_api

    before = github_api.get_issue(OWNER, REPO, issue)
    labels_before = [lbl["name"] for lbl in before.get("labels", [])]
    if label not in labels_before:
        print(json.dumps({"ok": True, "note": "label already absent", "labels": labels_before}))
        return 0
    github_api.remove_label(OWNER, REPO, issue, label)
    after = github_api.get_issue(OWNER, REPO, issue)
    labels_after = [lbl["name"] for lbl in after.get("labels", [])]
    ok = label not in labels_after
    print(json.dumps({"ok": ok, "labels_before": labels_before, "labels_after": labels_after}, indent=2))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--issue", type=int, required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--provider", default="gemini", choices=["gemini", "groq", "openrouter"])
    ap.add_argument("--model", default="gemini-3.6-flash")
    ap.add_argument("--execute-real-write", action="store_true")
    ap.add_argument("--rollback", action="store_true")
    ap.add_argument("--confirm", default="")
    args = ap.parse_args()
    validate_target(args.issue, args.label)

    if args.rollback:
        if args.confirm != rollback_string(args.issue, args.label):
            raise SystemExit(f"rollback needs --confirm {rollback_string(args.issue, args.label)!r}")
        return rollback(args.issue, args.label)
    if not args.execute_real_write:
        print(json.dumps(plan(args.issue, args.label), indent=2))
        return 0
    if args.confirm != confirm_string(args.issue, args.label):
        raise SystemExit(f"execution needs --confirm {confirm_string(args.issue, args.label)!r}")
    return execute(args.issue, args.label, args.provider, args.model)


if __name__ == "__main__":
    raise SystemExit(main())
