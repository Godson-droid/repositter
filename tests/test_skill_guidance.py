"""F2 guidance tests.

Payload shapes are the real openminion 0.1.27 ``skill list --json``
output reproduced 2026-12-18: a project ingest returns
``admission.pending``, the default list is empty, the repository
qualified list carries the pending version, and versionless show,
validate and debug return NOT_FOUND.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repositter.skill_guidance import (  # noqa: E402
    admit_command,
    diagnose,
    empty_list_hint,
    ingest_next_steps,
    render,
    versionless_not_found_hint,
)

HASH = "ec6cbba74f02e533e20f4dce7ddbd43e102792d56bd2d890b3f2f0c592d3223e"
ROOT = "/tmp/f2proof/repo"
EMPTY = {"ok": True, "skills": [], "pending_versions": []}
QUALIFIED_PENDING = {
    "ok": True,
    "skills": [],
    "pending_versions": [
        {
            "skill_id": "triage_rubric",
            "version_hash": HASH,
            "name": "triage-rubric",
            "status": "draft",
            "scope": "project",
            "repository_root": ROOT,
            "admission_state": "pending",
        }
    ],
}


def test_pending_repository_only_is_the_f2_state():
    d = diagnose(
        "triage_rubric",
        default_list=EMPTY,
        qualified_list=QUALIFIED_PENDING,
        repository_root=ROOT,
    )
    assert d.state == "pending_repository_only"
    assert d.exists is True
    assert d.version_hash == HASH
    assert d.scope == "project"
    assert "not data loss" in d.message
    assert d.next_commands[0] == f"openminion skill list --repository-root {ROOT}"
    assert f"openminion skill show triage_rubric --version {HASH}" in d.next_commands
    assert any("skill admit" in c for c in d.next_commands)


def test_default_only_absence_is_unknown_not_missing():
    d = diagnose("triage_rubric", default_list=EMPTY, repository_root=ROOT)
    assert d.state == "unknown_default_only"
    assert d.exists is None
    assert d.next_commands == (f"openminion skill list --repository-root {ROOT}",)


def test_absent_from_both_views_is_missing():
    d = diagnose(
        "nope", default_list=EMPTY, qualified_list=EMPTY, repository_root=ROOT
    )
    assert d.state == "not_found_anywhere"
    assert d.exists is False
    assert d.next_commands == ()


def test_admitted_visible_needs_no_commands():
    payload = {
        "ok": True,
        "skills": [
            {"skill_id": "triage_rubric", "version_hash": HASH, "scope": "global"}
        ],
        "pending_versions": [],
    }
    d = diagnose("triage_rubric", default_list=payload)
    assert d.state == "admitted_visible"
    assert d.exists is True
    assert d.next_commands == ()


def test_pending_visible_in_default_view():
    payload = {
        "ok": True,
        "skills": [],
        "pending_versions": [
            {"skill_id": "triage_rubric", "version_hash": HASH, "scope": "global"}
        ],
    }
    d = diagnose("triage_rubric", default_list=payload)
    assert d.state == "pending_visible_default"
    assert any("--version " + HASH in c for c in d.next_commands)
    assert any("skill admit" in c for c in d.next_commands)


def test_admitted_repository_only():
    payload = {
        "ok": True,
        "skills": [
            {
                "skill_id": "triage_rubric",
                "version_hash": HASH,
                "scope": "project",
                "repository_root": ROOT,
            }
        ],
        "pending_versions": [],
    }
    d = diagnose(
        "triage_rubric",
        default_list=EMPTY,
        qualified_list=payload,
        repository_root=ROOT,
    )
    assert d.state == "admitted_repository_only"
    assert not any("skill admit" in c for c in d.next_commands)


def test_ingest_next_steps_only_when_pending():
    result = {
        "ok": True,
        "skill_id": "triage_rubric",
        "version_hash": HASH,
        "warnings": ["parse.warning:h2_flattened_into_parent:goal", "admission.pending"],
        "repository_root": ROOT,
    }
    steps = ingest_next_steps(result)
    assert steps[0] == f"openminion skill list --repository-root {ROOT}"
    assert steps[1] == f"openminion skill show triage_rubric --version {HASH}"
    assert "skill admit" in steps[2]
    assert ingest_next_steps({**result, "warnings": []}) == []
    assert ingest_next_steps({"ok": True}) == []


def test_admit_command_keeps_verification_as_placeholders():
    command = admit_command("triage_rubric", HASH)
    assert "--expected-active-version-hash none" in command
    assert "--verification-check <check-name>" in command
    assert "--verification-evidence-ref <evidence-ref>" in command
    assert "--verification-result passed" in command


def test_hints_point_at_qualified_view_without_claiming_existence():
    hint = empty_list_hint()
    assert "--repository-root" in hint
    assert "skill admit" in hint
    assert "triage" not in hint
    lookup = versionless_not_found_hint("triage_rubric")
    assert "--repository-root" in lookup
    assert "--version <version-hash>" in lookup
    assert "If this skill was ingested" in lookup


def test_shell_quoting_for_paths_with_spaces():
    d = diagnose(
        "triage_rubric",
        default_list=EMPTY,
        repository_root="/tmp/my repo",
    )
    assert d.next_commands == (
        "openminion skill list --repository-root '/tmp/my repo'",
    )


def test_render_includes_state_message_and_commands():
    d = diagnose(
        "triage_rubric",
        default_list=EMPTY,
        qualified_list=QUALIFIED_PENDING,
        repository_root=ROOT,
    )
    text = render(d)
    assert "pending_repository_only" in text
    assert "Next:" in text
    assert HASH in text


def test_malformed_payloads_do_not_crash():
    d = diagnose(
        "triage_rubric",
        default_list={"skills": "broken", "pending_versions": [None, 3]},
        qualified_list={},
    )
    assert d.state == "not_found_anywhere"
