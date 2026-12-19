#!/usr/bin/env python3
"""Silent no op guard proof, 2026-12-19. Offline, no network.

Each scenario is a write path claiming success while nothing, or
the wrong thing, landed. The guard verdict must be a loud failure.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repositter import tools, triage  # noqa: E402
from repositter.schemas import TriageReport  # noqa: E402
from repositter.triage import ProjectConfig  # noqa: E402


def report():
    return TriageReport(item_number=805, item_kind="issue", title="x",
                        category="bug", priority="high", summary="s",
                        suggested_labels=["bug"], suggested_next_action="n")


class Result:
    run_id = "proof-run"
    text = "done"
    run_state = "completed"
    session_id = "s"
    thread_id = "thread-held"
    metadata = {}
    stats = {}


def main():
    scenarios = []
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        db_dir = project / ".openminion" / "memory"
        db_dir.mkdir(parents=True)
        con = sqlite3.connect(db_dir / "memory.db")
        con.execute("CREATE TABLE memory_records (key TEXT, content_json TEXT)")
        con.execute("INSERT INTO memory_records VALUES (?, ?)", (
            "fact:triaged_openminion_openminion_805",
            json.dumps("Triaged openminion/openminion issue #805 'old': "
                       "category=docs priority=low labels=documentation "
                       "on 2026-11-01")))
        con.commit()
        con.close()

        class RefusingAgent:
            def __init__(self, **kwargs):
                pass

            def run(self, prompt, timeout_seconds=None):
                return Result()  # claims done, writes nothing

        triage.Agent = RefusingAgent
        out = triage._record_reports(ProjectConfig(), object(), project,
                                     project / "run", [report()], "sess")
        scenarios.append({
            "scenario": "record agent silently refuses; stale docs "
                        "category record from an earlier run is in store",
            "ok": out["ok"], "missing_from_store": out["missing_from_store"],
            "error": out.get("error"),
            "caught": out["ok"] is False and out["missing_from_store"] == [805],
        })

        class HeldAgent:
            def __init__(self, **kwargs):
                pass

            def run(self, prompt, timeout_seconds=None, thread_id=None):
                result = Result()
                result.metadata = (
                    {"respond_kind": "assistant"} if prompt == "yes"
                    else {"respond_kind": "policy_confirmation_prompt"})
                return result

        triage.Agent = HeldAgent
        out = triage._propose_write(
            ProjectConfig(), object(), project / "run", [report()], "sess",
            approve_write=True, verify_issue=lambda o, r, n: {"labels": []})
        scenarios.append({
            "scenario": "approved label write silently does not land; "
                        "resumed run still reports applied",
            "ok": out["ok"], "label_landed": out["label_landed"],
            "error": out.get("error"),
            "caught": out["ok"] is False and out["label_landed"] is False,
        })

    tools.configure("owner", "repo")
    tools.github_api.add_labels = lambda o, r, n, labels: []
    tool_out = tools.propose_github_write(42, "add_label", label="bug")
    scenarios.append({
        "scenario": "write tool API returns no labels for the applied label",
        "tool_result": tool_out,
        "caught": tool_out.startswith("error") and "not verified" in tool_out,
    })

    template = json.loads((ROOT / "config/agents.example.json").read_text())
    inline = [name for name, values in template["providers"].items()
              if "api_key" in values]
    scenarios.append({
        "scenario": "example config inline api_key check",
        "providers_with_inline_api_key": inline,
        "caught": inline == [],
    })

    proof = {"date": "2026-12-19", "network_touched": False,
             "scenarios": scenarios,
             "all_caught": all(s["caught"] for s in scenarios)}
    dest = Path(__file__).with_name("silent-noop-proof.json")
    dest.write_text(json.dumps(proof, indent=2) + "\n")
    print(json.dumps(proof, indent=2))
    return 0 if proof["all_caught"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
