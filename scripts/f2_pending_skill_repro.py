#!/usr/bin/env python3
"""Offline reproduction of the narrowed F2 gap (openminion issue 1275).

What this proves, on the pinned SDK in .venv, with no network, model,
credential or external write:

1. Project scope: ingest succeeds with admission.pending, the default
   `skill list` prints "No skills found." with no pointer to the
   repository qualified view, the repository qualified list exposes the
   pending skill, versionless show returns NOT_FOUND with no admission
   hint, and show with the version hash succeeds.
2. Global scope control: the default list does expose the pending
   skill, so the gap is specific to the project scope default view and
   to versionless lookup, not a general pending invisibility.

Exit code 0 means the narrowed behaviour reproduced exactly as
documented. Exit code 1 means the SDK behaviour changed, which is
itself the signal to update FINDINGS.md and the confirmation matrix.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / ".venv/bin/openminion"
SKILL_MD = "# Skill: Repro Rubric\n\n## Goal\n\nClassify one item.\n"


def run_cli(home: Path, *args: str) -> tuple[int, str]:
    env = {
        **os.environ,
        "OPENMINION_HOME": str(home),
        "NO_PROXY": "localhost,127.0.0.1",
        "no_proxy": "localhost,127.0.0.1",
    }
    result = subprocess.run(
        [str(EXE), "skill", *args],
        cwd=home,
        env=env,
        text=True,
        capture_output=True,
        timeout=120,
    )
    return result.returncode, (result.stdout + result.stderr).strip()


def parse_json(text: str) -> dict:
    start = text.find("{")
    return json.loads(text[start:]) if start >= 0 else {}


def scenario(scope: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"f2-{scope}-") as tmp:
        base = Path(tmp)
        repo = base / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        (repo / "SKILL.md").write_text(SKILL_MD)
        home = base / "home"
        home.mkdir()

        ingest_args = [
            "ingest", "--file", str(repo / "SKILL.md"),
            "--name", "repro-rubric", "--scope", scope,
            "--trust", "trusted_local",
        ]
        if scope == "project":
            ingest_args += ["--repository-root", str(repo)]
        code, out = run_cli(home, *ingest_args)
        ingest = parse_json(out)
        skill_id = ingest.get("skill_id", "")
        version = ingest.get("version_hash", "")

        _, default_list = run_cli(home, "list")
        _, qualified_list = run_cli(
            home, "list", "--repository-root", str(repo)
        )
        show_code, show_out = run_cli(home, "show", skill_id)
        show = parse_json(show_out)
        versioned_code, _ = run_cli(
            home, "show", skill_id, "--version", version
        )
        if scope == "project":
            missing_code, missing_out = run_cli(home, "show", "no_such_skill")
            _, validate_out = run_cli(home, "validate", skill_id)
            _, debug_out = run_cli(home, "debug", skill_id)
        else:
            missing_code, missing_out, validate_out, debug_out = 0, "{}", "{}", "{}"
        missing = parse_json(missing_out)

        return {
            "scope": scope,
            "ingest_ok": bool(ingest.get("ok")),
            "ingest_warnings": ingest.get("warnings", []),
            "skill_id": skill_id,
            "default_list": default_list,
            "default_list_shows_pending": "pending admission" in default_list,
            "qualified_list_shows_pending": "pending admission" in qualified_list,
            "versionless_show_code": show.get("error", {}).get("code"),
            "versionless_show_message": show.get("error", {}).get("message"),
            "versionless_show_details": show.get("error", {}).get("details"),
            "versioned_show_exit": versioned_code,
            "missing_show_code": missing.get("error", {}).get("code"),
            "missing_show_message": missing.get("error", {}).get("message"),
            "ingest_exit": code,
            "versionless_show_exit": show_code,
            "missing_show_exit": missing_code,
            "versionless_validate_code": parse_json(validate_out)
            .get("error", {})
            .get("code"),
            "versionless_debug_code": parse_json(debug_out)
            .get("error", {})
            .get("code"),
        }


def main() -> int:
    if not EXE.exists():
        print(json.dumps({"ok": False, "error": f"missing {EXE}"}))
        return 1
    project = scenario("project")
    control = scenario("global")
    checks = {
        "project_ingest_pending": project["ingest_ok"]
        and "admission.pending" in project["ingest_warnings"],
        "project_default_list_empty_no_hint": project["default_list"]
        == "No skills found.",
        "project_qualified_list_exposes_pending": project[
            "qualified_list_shows_pending"
        ],
        "project_versionless_show_not_found": project["versionless_show_code"]
        == "NOT_FOUND",
        "project_versioned_show_works": project["versioned_show_exit"] == 0,
        "pending_and_missing_indistinguishable": (
            project["versionless_show_code"] == project["missing_show_code"]
            and project["versionless_show_message"]
            == project["missing_show_message"]
        ),
        "global_control_default_list_exposes_pending": control[
            "default_list_shows_pending"
        ],
        "project_versionless_validate_debug_not_found": project[
            "versionless_validate_code"
        ]
        == "NOT_FOUND"
        and project["versionless_debug_code"] == "NOT_FOUND",
    }
    ok = all(checks.values())
    print(json.dumps(
        {"ok": ok, "checks": checks, "project": project, "global": control},
        indent=2,
    ))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
