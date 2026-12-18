"""Guarded real GitHub write proof on the operator's own scratch repo.

Default mode is a dry run: it prints the exact plan and touches no
network. Execution requires --execute-real-write plus an exact
confirmation string naming owner, repo, issue and label, and then a
second exact approval typed at the policy hold itself. Before any
model, relay or runtime starts, an authenticated preflight proves the
credential in use belongs to the repo owner and can write to the repo
and that the issue is open without the target label; a rejected
credential (the 2026-12-18 attempt died on a stale custom.github 401
that was only inferred afterwards) now aborts the run up front with
the upstream status and message recorded. The only real write this
process can make is one add_labels call for the approved tuple; every
other write entry point and every other non GET request is blocked by
sentinels that record each attempt, its HTTP outcome and any error.
Rollback is a separate confirmed mode that removes the one label and
reads the issue back.

Credential routes, in order (see repositter/github_api.py): an own
token in the GITHUB_TOKEN environment variable (the judge reproducible
route: a fine grained token with Issues read and write on the
operator's own scratch repo only), then the registered custom.github
surrogate. The value is never printed or recorded; artifacts carry
only the route name, the login and the permissions.

Nothing here runs without the operator's explicit approval of the
exact tuple. See docs/REAL_WRITE_PROOF_PLAN.md.
"""

from __future__ import annotations

import argparse
import hashlib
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


def confirm_string(issue: int, label: str, owner: str = OWNER, repo: str = REPO) -> str:
    return f"APPROVE {owner}/{repo}#{issue} label {label}"


def rollback_string(issue: int, label: str, owner: str = OWNER, repo: str = REPO) -> str:
    return f"ROLLBACK {owner}/{repo}#{issue} label {label}"


def validate_target(issue: int, label: str, owner: str = OWNER, repo: str = REPO) -> None:
    if issue <= 0:
        raise SystemExit("issue must be a positive integer")
    if label not in ALLOWED_LABELS:
        raise SystemExit(f"label must be one of {sorted(ALLOWED_LABELS)}")
    for part, name in ((owner, "owner"), (repo, "repo")):
        if not part or "/" in part or any(ch.isspace() for ch in part):
            raise SystemExit(f"{name} must be a single GitHub path segment")


def plan(issue: int, label: str, owner: str = OWNER, repo: str = REPO) -> dict:
    from repositter import github_api

    return {
        "mode": "dry-run",
        "target": f"{owner}/{repo}#{issue}",
        "label": label,
        "only_write": f"POST /repos/{owner}/{repo}/issues/{issue}/labels "
        f'{{"labels": ["{label}"]}} exactly once, after the hold',
        "preflight_before_model": [
            "GET /user (authenticated, no unauthenticated fallback): login must equal owner",
            f"GET /repos/{owner}/{repo}: push or admin permission required",
            f"GET /repos/{owner}/{repo}/issues/{issue}: open, target label absent",
        ],
        "credential_source": github_api.credential_source(),
        "closed_loop": "correction learning, profile update, secondary proposal, "
        "promotion, approval, one real write, readback, verifier hash; "
        "execution requires --closed-loop <file>",
        "approval_at_hold": confirm_string(issue, label, owner, repo),
        "rollback": rollback_string(issue, label, owner, repo),
        "network_touched": False,
    }


def run_preflight(github_api, owner: str, repo: str, issue: int, label: str) -> dict:
    """Authenticated auth and target check, before any model call.

    Returns a record safe for artifacts. Never raises for an upstream
    rejection: the failure is the record (ok false, http_status,
    message), so a dead credential is captured, not inferred.
    """
    record: dict = {"target": f"{owner}/{repo}#{issue}", "label": label, "ok": False}
    try:
        record["auth"] = github_api.auth_preflight(owner, repo)
    except Exception as exc:  # GitHubAPIError carries status and payload
        record["stage"] = "auth"
        record["error"] = (
            exc.as_dict() if hasattr(exc, "as_dict")
            else {"message": f"{type(exc).__name__}: {exc}"}
        )
        return record
    try:
        before = github_api.get_issue(owner, repo, issue)
    except Exception as exc:
        record["stage"] = "issue_readback"
        record["error"] = (
            exc.as_dict() if hasattr(exc, "as_dict")
            else {"message": f"{type(exc).__name__}: {exc}"}
        )
        return record
    labels_before = [lbl["name"] for lbl in before.get("labels", [])]
    record["issue_state"] = before.get("state")
    record["labels_before"] = labels_before
    record["issue_title"] = str(before.get("title", ""))[:200]
    record["issue_body_excerpt"] = str(before.get("body") or "")[:1200]
    if before.get("state") != "open":
        record["stage"] = "issue_state"
        record["error"] = {"message": f"issue #{issue} is not open"}
        return record
    if label in labels_before:
        record["stage"] = "label_absent"
        record["error"] = {"message": f"label {label!r} already present; pick another tuple"}
        return record
    record["ok"] = True
    return record


class WriteSentinel:
    """Wraps every write route for the duration of the proof.

    Exactly one add_labels for the exact approved tuple may reach the
    transport, and its outcome is recorded either way: HTTP status and
    sanitised payload from the request layer, or the raised error.
    Every other write, and any second attempt, is blocked and
    recorded. This is what the 2026-12-18 attempt lacked: the write
    call was counted before it ran and its 401 was never captured.
    """

    def __init__(self, owner: str, repo: str, issue: int, label: str,
                 real_add_labels, real_request):
        self.owner, self.repo, self.issue, self.label = owner, repo, issue, label
        self._real_add_labels = real_add_labels
        self._real_request = real_request
        self.labels_path = f"/repos/{owner}/{repo}/issues/{issue}/labels"
        self.write_calls: list[dict] = []      # exact tuple attempts, with outcome
        self.blocked_calls: list[str] = []
        self.request_log: list[dict] = []      # non GET transport outcomes

    @property
    def write_error(self) -> dict | None:
        for call in self.write_calls:
            if call.get("outcome") == "error":
                return call.get("error")
        return None

    def guarded_add_labels(self, owner, repo, number, labels):
        if (owner, repo, number, list(labels)) != (self.owner, self.repo, self.issue, [self.label]):
            self.blocked_calls.append(f"add_labels {owner}/{repo}#{number} {labels}")
            raise AssertionError("write outside approved tuple blocked")
        if self.write_calls:
            self.blocked_calls.append("second add_labels")
            raise AssertionError("second write blocked; exactly one allowed")
        attempt = {"owner": owner, "repo": repo, "number": number,
                   "labels": [self.label], "outcome": "attempted"}
        self.write_calls.append(attempt)
        try:
            result = self._real_add_labels(owner, repo, number, labels)
        except Exception as exc:
            attempt["outcome"] = "error"
            attempt["error"] = (
                exc.as_dict() if hasattr(exc, "as_dict")
                else {"message": f"{type(exc).__name__}: {exc}"}
            )
            raise
        attempt["outcome"] = "ok"
        return result

    def blocked(self, name: str):
        def _raise(*args, **kwargs):
            self.blocked_calls.append(name)
            raise AssertionError(f"{name} blocked during real write proof")
        return _raise

    def guarded_request(self, method, path, body=None, auth=True, **kwargs):
        if method == "GET":
            return self._real_request(method, path, body, auth=auth, **kwargs)
        if method == "POST" and path == self.labels_path and body == {"labels": [self.label]}:
            status, payload = self._real_request(method, path, body, auth=auth, **kwargs)
            entry = {"method": method, "path": path, "http_status": status}
            if status not in (200, 201):
                from repositter.github_api import _safe_payload

                entry["error_payload"] = _safe_payload(payload)
            self.request_log.append(entry)
            return status, payload
        self.blocked_calls.append(f"{method} {path}")
        raise AssertionError(f"request outside approved tuple blocked: {method} {path}")

    def install(self, github_api) -> dict:
        """Patch the module write routes; returns originals to restore."""
        originals = {
            name: getattr(github_api, name)
            for name in ("add_labels", "add_comment", "create_issue",
                         "create_label", "remove_label", "_request")
        }
        github_api.add_labels = self.guarded_add_labels
        github_api.add_comment = self.blocked("add_comment")
        github_api.create_issue = self.blocked("create_issue")
        github_api.create_label = self.blocked("create_label")
        github_api.remove_label = self.blocked("remove_label")
        github_api._request = self.guarded_request
        return originals

    @staticmethod
    def restore(github_api, originals: dict) -> None:
        for name, fn in originals.items():
            setattr(github_api, name, fn)


# --- closed loop chain: correction, profile, secondary, approval, write ---
#
# The real write is not a standalone label click. It is the final step
# of the loop RepoSitter already proves in pieces: a maintainer
# correction is recorded, the repo semantics profile learns from it on
# approval, a secondary proposal is held beside the corrected primary,
# the profile promotion decision is taken with its evidence, the exact
# approval is typed at the OpenMinion policy hold, one real write
# lands, the issue is read back, and every stage is hash linked into
# one verifier record a judge can recompute offline. A rival showing
# classification alone, a mock approval alone or a write alone does
# not close this loop; the chain is the moat and it only counts when
# the final label equals the approved label.

CATEGORY_TO_LABEL = {"bug": "bug", "feature": "enhancement",
                     "docs": "documentation", "question": "question"}
LABEL_TO_CATEGORY = {v: k for k, v in CATEGORY_TO_LABEL.items()}


def _canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def _stage_hash(previous: str, stage: dict) -> str:
    return hashlib.sha256((previous + _canonical(stage)).encode()).hexdigest()


def build_closed_loop(loop_input: dict, owner: str, repo: str, issue: int,
                      label: str, item: dict) -> dict:
    """Run correction learning, profile update and secondary proposal
    locally and return the hash linked chain up to the approval stage.

    loop_input: {primary_category, correction: {to_category, source},
    history: [{number, title, body_excerpt, category}], history_source}.
    History must be disjoint from the target issue: learning from the
    item being written would manufacture the evidence. Raises
    ValueError with the reason when the loop does not end at the
    approved label; the caller aborts before any model call.
    """
    from repositter import taxonomy

    primary = loop_input.get("primary_category")
    correction = loop_input.get("correction") or {}
    history = loop_input.get("history") or []
    if primary not in CATEGORY_TO_LABEL:
        raise ValueError(f"primary_category must be one of {sorted(CATEGORY_TO_LABEL)}")
    if correction.get("to_category") not in CATEGORY_TO_LABEL:
        raise ValueError("correction.to_category must be a known category")
    if not history:
        raise ValueError("closed loop needs a non empty disjoint history")
    numbers = [row.get("number") for row in history]
    if issue in numbers:
        raise ValueError("history contains the target issue; it must be disjoint")
    for row in history:
        if row.get("category") not in CATEGORY_TO_LABEL:
            raise ValueError(f"history row {row.get('number')} has no known category")

    slug = f"{owner}/{repo}"
    cell = taxonomy.surface_cell(item)
    profile_before = taxonomy.build_semantics_profile(slug, history)
    correction_record = {
        "repo": slug, "cell": cell, "from_category": primary,
        "to_category": correction["to_category"],
        "source": correction.get("source", "maintainer correction on approval"),
        "history_source": loop_input.get("history_source", "operator supplied"),
        "history_n": len(history), "history_numbers": numbers,
    }
    profile_after = taxonomy.apply_correction(
        profile_before, {"repo": slug, "cell": cell,
                         "to_category": correction["to_category"]})
    if profile_after.get("corrections_applied", 0) != 1:
        raise ValueError("correction did not update the semantics profile")
    corrected = correction["to_category"]
    secondary = taxonomy.secondary_question_proposal(item, corrected)
    final, _held_secondary, promotion = taxonomy.promote_v7(
        item, corrected, secondary, profile_after)
    final_label = CATEGORY_TO_LABEL[final]
    if final_label != label:
        raise ValueError(
            f"closed loop ends at label {final_label!r}, not the approved "
            f"label {label!r}; refusing to write a label the loop did not propose")

    stages = [
        {"stage": "correction_learning", **correction_record},
        {"stage": "profile_update",
         "profile_n_before": profile_before["n"],
         "profile_n_after": profile_after["n"],
         "corrections_applied": profile_after["corrections_applied"],
         "cell": cell,
         "cell_after": (profile_after.get("cells") or {}).get(cell, {})},
        {"stage": "secondary_proposal", "primary_category": corrected,
         "secondary_category": secondary,
         "note": "held beside the primary, never counted as primary recall"},
        {"stage": "profile_promotion", "promotion": promotion,
         "final_category": final, "final_label": final_label},
        {"stage": "approval", "target": f"{slug}#{issue}", "label": label,
         "confirm_string": confirm_string(issue, label, owner, repo)},
    ]
    previous = "repositter-closed-loop-v1"
    for stage in stages:
        stage["hash"] = _stage_hash(previous, {k: v for k, v in stage.items() if k != "hash"})
        previous = stage["hash"]
    return {"stages": stages, "chain_hash_before_write": previous,
            "final_category": final, "final_label": final_label}


def finalise_closed_loop(chain: dict, labels_after: list, label: str,
                         write_calls: list) -> dict:
    """Append the readback stage and the verifier hash. The verifier
    hash covers every stage, so changing any earlier record (the
    correction, the profile, the secondary, the approval tuple or the
    readback) changes it; verify_closed_loop recomputes it offline."""
    readback = {"stage": "readback", "labels_after": labels_after,
                "label_landed": label in labels_after,
                "write_attempts": len(write_calls),
                "write_outcomes": [c.get("outcome") for c in write_calls]}
    readback["hash"] = _stage_hash(chain["chain_hash_before_write"], readback)
    stages = chain["stages"] + [readback]
    verifier = hashlib.sha256(
        _canonical({"stages": stages, "final_label": chain["final_label"]}).encode()
    ).hexdigest()
    return {**chain, "stages": stages, "verifier_hash": verifier,
            "closed": bool(readback["label_landed"] and len(write_calls) == 1
                           and write_calls[0].get("outcome") == "ok")}


def verify_closed_loop(chain: dict) -> bool:
    """Offline recomputation of every stage hash and the verifier hash."""
    previous = "repositter-closed-loop-v1"
    for stage in chain.get("stages", []):
        expected = _stage_hash(previous, {k: v for k, v in stage.items() if k != "hash"})
        if stage.get("hash") != expected:
            return False
        previous = expected
    verifier = hashlib.sha256(
        _canonical({"stages": chain["stages"],
                    "final_label": chain["final_label"]}).encode()).hexdigest()
    return verifier == chain.get("verifier_hash")


def build_loop_history(github_api, owner: str, repo: str, issue: int,
                       primary: str, correction_to: str) -> dict:
    """Build the closed loop input from the operator's own closed,
    labelled issues, excluding the target. Reads only. The correction
    itself is the operator's maintainer decision, named as such."""
    history = []
    for item in github_api.list_closed_items(owner, repo):
        if item["number"] == issue:
            continue
        category = next((LABEL_TO_CATEGORY[l] for l in item["labels"]
                         if l in LABEL_TO_CATEGORY), None)
        if category:
            history.append({"number": item["number"], "title": item["title"],
                            "body_excerpt": item["body_excerpt"], "category": category})
    return {
        "primary_category": primary,
        "correction": {"to_category": correction_to,
                       "source": "maintainer correction on approval"},
        "history": history,
        "history_source": f"closed labelled issues of {owner}/{repo}, target excluded",
    }


def execute(issue: int, label: str, provider: str, model: str,
            owner: str = OWNER, repo: str = REPO,
            preflight_only: bool = False,
            closed_loop_path: str = "") -> int:
    from repositter import github_api

    sdk_version = importlib.metadata.version("openminion")
    if sdk_version != "0.1.27":
        raise SystemExit(f"expected openminion 0.1.27, found {sdk_version}")

    # Preflight first, before relay, runtime or any model call: a
    # rejected credential aborts here with the upstream error recorded.
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    preflight = run_preflight(github_api, owner, repo, issue, label)
    preflight["sdk_version"] = sdk_version
    (RUN_DIR / "preflight.json").write_text(json.dumps(preflight, indent=2), encoding="utf-8")
    print(json.dumps({"preflight": preflight}, indent=2))
    if not preflight["ok"]:
        print("ABORT: preflight failed; no model call, no write attempted")
        return 2
    if preflight_only:
        print("Preflight only: credential and target verified, no model call, no write")
        return 0

    # Closed loop gate: the write is the final step of correction
    # learning, profile update, secondary proposal and promotion, so
    # execution requires the loop input and the loop must end at the
    # approved label. Built locally after preflight, before the model.
    if not closed_loop_path:
        print("ABORT: execution needs --closed-loop <file> so the write is the "
              "final step of the correction learning loop; build one with "
              "--build-closed-loop or supply the operator history file")
        return 2
    loop_input = json.loads(Path(closed_loop_path).read_text(encoding="utf-8"))
    item = {"title": preflight.get("issue_title", ""),
            "body_excerpt": preflight.get("issue_body_excerpt", "")}
    try:
        chain = build_closed_loop(loop_input, owner, repo, issue, label, item)
    except ValueError as exc:
        print(f"ABORT: closed loop refused before any model call: {exc}")
        return 2
    (RUN_DIR / "closed_loop.json").write_text(json.dumps(chain, indent=2), encoding="utf-8")
    print(json.dumps({"closed_loop": {
        "final_label": chain["final_label"],
        "stages": [st["stage"] for st in chain["stages"]],
        "chain_hash_before_write": chain["chain_hash_before_write"],
    }}, indent=2))

    from openminion.api.runtime import APIRuntime

    from repositter import tools as triage_tools, triage
    from repositter.relay import start_relay
    from repositter.schemas import TriageReport

    labels_before = preflight["labels_before"]
    sentinel = WriteSentinel(owner, repo, issue, label,
                             github_api.add_labels, github_api._request)
    originals = sentinel.install(github_api)

    cfg = triage.ProjectConfig(owner=owner, repo=repo, provider=provider, model=model)
    triage_tools.configure(owner, repo)
    report = TriageReport(
        item_number=issue,
        item_kind="issue",
        title=preflight.get("issue_title", ""),
        category="docs" if label == "documentation" else "other",
        priority="low",
        summary="Real write proof on the operator scratch repo. One label, approval held.",
        suggested_labels=[label],
        suggested_next_action="Hold at the policy gate, then resume only on exact approval.",
    )

    def approve_at_hold(held: dict) -> bool:
        # The held proposal must be the approved tuple, and readback
        # at the gate must show nothing written yet.
        if held.get("item") != issue or held.get("label") != label:
            print(f"ABORT: held proposal {held.get('item')}/{held.get('label')} "
                  f"is not the approved tuple {issue}/{label}")
            return False
        at_hold = github_api.get_issue(owner, repo, issue)
        labels_at_hold = [lbl["name"] for lbl in at_hold.get("labels", [])]
        print(json.dumps({
            "held": held.get("respond_kind"),
            "write_calls_at_hold": len(sentinel.write_calls),
            "labels_at_hold": labels_at_hold,
            "target_label_present_at_hold": label in labels_at_hold,
        }, indent=2))
        if sentinel.write_calls or label in labels_at_hold:
            print("ABORT: write state at hold is not clean")
            return False
        typed = input(f"Type exactly: {confirm_string(issue, label, owner, repo)}\n> ")
        return typed.strip() == confirm_string(issue, label, owner, repo)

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
                "write_calls_at_hold": len(sentinel.write_calls),
                "respond_kind": held["respond_kind"],
            },
        )
    finally:
        try:
            runtime.close()
        except Exception:
            pass
        relay_server.shutdown()
        WriteSentinel.restore(github_api, originals)

    after = github_api.get_issue(owner, repo, issue)
    labels_after = [lbl["name"] for lbl in after.get("labels", [])]
    summary = {
        "sdk_version": sdk_version,
        "provider": provider,
        "model": model,
        "target": f"{owner}/{repo}#{issue}",
        "issue_url": after.get("html_url", ""),
        "label": label,
        "preflight": preflight,
        "labels_before": labels_before,
        "propose": propose,
        "write_calls": sentinel.write_calls,
        "write_error": sentinel.write_error,
        "request_log": sentinel.request_log,
        "blocked_calls": sentinel.blocked_calls,
        "labels_after": labels_after,
        "label_landed": label in labels_after,
        "second_policy_prompt": bool(propose.get("second_policy_prompt")),
        "relay_requests": relay_state.count,
        "seconds": round(time.time() - started, 1),
        "rollback": rollback_string(issue, label, owner, repo),
    }
    chain = finalise_closed_loop(chain, labels_after, label, sentinel.write_calls)
    summary["closed_loop"] = chain
    summary["verifier_hash"] = chain["verifier_hash"]
    (RUN_DIR / "closed_loop.json").write_text(json.dumps(chain, indent=2), encoding="utf-8")
    summary["ok"] = bool(chain["closed"] and verify_closed_loop(chain) and
        propose.get("ok") and propose.get("held") and propose.get("approved")
        and summary["label_landed"] and len(sentinel.write_calls) == 1
        and sentinel.write_calls[0].get("outcome") == "ok"
        and sentinel.write_error is None
        and not summary["second_policy_prompt"]
        and (propose.get("on_held") or {}).get("write_calls_at_hold") == 0
    )
    (RUN_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if summary["ok"] else 1


def rollback(issue: int, label: str, owner: str = OWNER, repo: str = REPO) -> int:
    from repositter import github_api

    auth = github_api.auth_preflight(owner, repo)  # same own repo gate as the write
    before = github_api.get_issue(owner, repo, issue)
    labels_before = [lbl["name"] for lbl in before.get("labels", [])]
    if label not in labels_before:
        print(json.dumps({"ok": True, "auth": auth, "note": "label already absent",
                          "labels": labels_before}, indent=2))
        return 0
    try:
        github_api.remove_label(owner, repo, issue, label)
    except Exception as exc:
        error = exc.as_dict() if hasattr(exc, "as_dict") else {"message": str(exc)}
        print(json.dumps({"ok": False, "auth": auth, "error": error,
                          "labels_before": labels_before}, indent=2))
        return 1
    after = github_api.get_issue(owner, repo, issue)
    labels_after = [lbl["name"] for lbl in after.get("labels", [])]
    ok = label not in labels_after
    print(json.dumps({"ok": ok, "auth": auth, "labels_before": labels_before,
                      "labels_after": labels_after}, indent=2))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--owner", default=OWNER,
                    help="repo owner; preflight requires the credential login to equal it")
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--issue", type=int, required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--provider", default="gemini", choices=["gemini", "groq", "openrouter"])
    ap.add_argument("--model", default="gemini-3.6-flash")
    ap.add_argument("--execute-real-write", action="store_true")
    ap.add_argument("--preflight-only", action="store_true",
                    help="authenticated auth and target reads only; no model call, no write")
    ap.add_argument("--closed-loop", default="",
                    help="closed loop input JSON; required for execution")
    ap.add_argument("--build-closed-loop", default="",
                    help="write closed loop input from own closed labelled issues (reads only) and exit")
    ap.add_argument("--primary-category", default="")
    ap.add_argument("--correction-to", default="")
    ap.add_argument("--rollback", action="store_true")
    ap.add_argument("--confirm", default="")
    args = ap.parse_args()
    validate_target(args.issue, args.label, args.owner, args.repo)

    if args.build_closed_loop:
        from repositter import github_api

        if args.primary_category not in CATEGORY_TO_LABEL or args.correction_to not in CATEGORY_TO_LABEL:
            raise SystemExit("--build-closed-loop needs --primary-category and "
                             "--correction-to in bug, feature, docs, question")
        auth = github_api.auth_preflight(args.owner, args.repo)
        loop_input = build_loop_history(github_api, args.owner, args.repo,
                                        args.issue, args.primary_category,
                                        args.correction_to)
        Path(args.build_closed_loop).write_text(
            json.dumps(loop_input, indent=2), encoding="utf-8")
        print(json.dumps({"ok": bool(loop_input["history"]), "auth": auth,
                          "history_n": len(loop_input["history"]),
                          "written": args.build_closed_loop}, indent=2))
        return 0 if loop_input["history"] else 2
    if args.rollback:
        expected = rollback_string(args.issue, args.label, args.owner, args.repo)
        if args.confirm != expected:
            raise SystemExit(f"rollback needs --confirm {expected!r}")
        return rollback(args.issue, args.label, args.owner, args.repo)
    if args.preflight_only:
        return execute(args.issue, args.label, args.provider, args.model,
                       args.owner, args.repo, preflight_only=True)
    if not args.execute_real_write:
        print(json.dumps(plan(args.issue, args.label, args.owner, args.repo), indent=2))
        return 0
    expected = confirm_string(args.issue, args.label, args.owner, args.repo)
    if args.confirm != expected:
        raise SystemExit(f"execution needs --confirm {expected!r}")
    return execute(args.issue, args.label, args.provider, args.model, args.owner, args.repo,
                   closed_loop_path=args.closed_loop)


if __name__ == "__main__":
    raise SystemExit(main())
