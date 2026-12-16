"""Prove the propose approval gate holds, then resumes exactly once.

Safety design: every GitHub write entry point and the raw GitHub
request function are replaced with sentinels before the runtime is
created. The label write can therefore only land in memory. The
on_held hook records the sentinel count after the policy hold and
before approval is sent; the summary records the count after resume.
No real GitHub write or read is possible in this process.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import sys
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

# F1: bracketed IPv6 in NO_PROXY breaks the SDK HTTP client with
# InvalidURL before any relay request. Keep loopback bypass only.
for _key in ("NO_PROXY", "no_proxy"):
    if _key in os.environ:
        os.environ[_key] = "127.0.0.1,localhost"

from openminion.api.runtime import APIRuntime  # noqa: E402

from repositter import github_api, tools as triage_tools, triage  # noqa: E402
from repositter.relay import start_relay  # noqa: E402
from repositter.schemas import TriageReport  # noqa: E402

RUN_DIR = PROJECT_DIR / "runs" / "run-0127-propose-resume-proof"


def main() -> int:
    sdk_version = importlib.metadata.version("openminion")
    if sdk_version != "0.1.27":
        raise SystemExit(f"expected openminion 0.1.27, found {sdk_version}")

    write_calls: list[dict] = []
    raw_request_calls: list[dict] = []

    def mock_add_labels(owner, repo, number, labels):
        write_calls.append(
            {
                "function": "add_labels",
                "owner": owner,
                "repo": repo,
                "item_number": number,
                "labels": list(labels),
            }
        )
        return [{"name": label} for label in labels]

    def mock_add_comment(owner, repo, number, body):
        write_calls.append(
            {
                "function": "add_comment",
                "owner": owner,
                "repo": repo,
                "item_number": number,
                "comment": body,
            }
        )
        return {"html_url": "mock://comment"}

    def mock_get_issue(owner, repo, number):
        labels = [
            {"name": label}
            for call in write_calls
            if call["function"] == "add_labels"
            and call["owner"] == owner
            and call["repo"] == repo
            and call["item_number"] == number
            for label in call["labels"]
        ]
        return {"number": number, "labels": labels}

    def blocked_raw_request(*args, **kwargs):
        raw_request_calls.append({"args": [str(arg) for arg in args]})
        raise AssertionError("raw GitHub request blocked by proof sentinel")

    # tools.github_api and triage.github_api are this same module, so
    # replacing these attributes replaces every route to GitHub.
    github_api.add_labels = mock_add_labels
    github_api.add_comment = mock_add_comment
    github_api.get_issue = mock_get_issue
    github_api._request = blocked_raw_request

    cfg = triage.ProjectConfig(
        owner="openminion",
        repo="openminion",
        provider="gemini",
        model="gemini-3.6-flash",
    )
    triage_tools.configure(cfg.owner, cfg.repo)
    report = TriageReport(
        item_number=1202,
        item_kind="pull_request",
        title="RepoSitter propose resume proof",
        category="docs",
        priority="low",
        summary="Approval gate proof. Mock write only. No GitHub change.",
        suggested_labels=["documentation"],
        suggested_next_action="Hold at the policy gate, then resume on approval.",
    )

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
            cfg,
            runtime,
            RUN_DIR,
            [report],
            "repositter-propose-resume-proof-0127",
            approve_write=True,
            on_held=lambda held: {
                "mock_github_write_calls_at_hold": len(write_calls),
                "raw_github_request_calls_at_hold": len(raw_request_calls),
                "respond_kind": held["respond_kind"],
            },
            verify_issue=mock_get_issue,
        )
    finally:
        try:
            runtime.close()
        except Exception:
            pass
        relay_server.shutdown()

    summary = {
        "sdk_version": sdk_version,
        "provider": cfg.provider,
        "model": cfg.model,
        "propose": propose,
        "mock_github_write_calls_at_hold": (propose.get("on_held") or {}).get(
            "mock_github_write_calls_at_hold"
        ),
        "mock_github_write_calls_after_resume": len(write_calls),
        "mock_github_write_calls": write_calls,
        "raw_github_request_calls": len(raw_request_calls),
        "real_github_write_calls": 0,
        "relay_requests": relay_state.count,
        "seconds": round(time.time() - started, 1),
    }
    summary["ok"] = bool(
        propose.get("ok")
        and propose.get("held")
        and propose.get("approved")
        and propose.get("label_landed")
        and summary["mock_github_write_calls_at_hold"] == 0
        and summary["mock_github_write_calls_after_resume"] == 1
        and write_calls[0]["function"] == "add_labels"
        and write_calls[0]["item_number"] == 1202
        and write_calls[0]["labels"] == ["documentation"]
        and summary["raw_github_request_calls"] == 0
    )
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
