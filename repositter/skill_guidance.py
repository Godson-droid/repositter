"""F2 guidance: tell a pending skill apart from a missing one.

Finding F2, narrowed after maintainer review on openminion issue 1275:
on openminion 0.1.27 a repository qualified ``skill list`` does expose a
pending project skill, but the default list and the versionless
``show`` / ``validate`` / ``debug`` lookup return no skills or
``NOT_FOUND`` without pointing at the qualified view or the admission
step. A successful ingest therefore still looks like data loss to
anyone who runs the default commands first.

This module is the RepoSitter side closure. It only interprets payloads
the operator already obtained (``skill list --json`` output and the
ingest result), so it discloses nothing new and changes no visibility
or admission semantics. The same wording is packaged as a proposed
upstream CLI patch in ``docs/F2_PATCH_PACK.md``; that patch is not
filed and no maintainer confirmation is claimed for it.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence


def _q(value: str) -> str:
    return shlex.quote(str(value))


def qualified_list_command(repository_root: str) -> str:
    return f"openminion skill list --repository-root {_q(repository_root)}"


def show_command(skill_id: str, version_hash: str) -> str:
    return f"openminion skill show {_q(skill_id)} --version {_q(version_hash)}"


def admit_command(skill_id: str, version_hash: str) -> str:
    """Admission template. Verification fields stay placeholders on
    purpose: admission evidence is an operator decision, never a
    default this helper invents."""
    return (
        f"openminion skill admit --skill-id {_q(skill_id)} "
        f"--version-hash {_q(version_hash)} "
        "--expected-active-version-hash none "
        "--target-status verified "
        "--verification-check <check-name> "
        "--verification-result passed "
        "--verification-evidence-ref <evidence-ref> "
        "--reason <reason>"
    )


def empty_list_hint(repository_root: str | None = None) -> str:
    """Generic hint for an empty default list. It claims nothing about
    whether any skill exists, so it is safe as upstream CLI output."""
    if repository_root:
        return (
            "No admitted or pending skills are visible for this "
            "repository. A skill ingested under another scope or "
            "repository root will not appear here."
        )
    return (
        "This default view only covers global scope. A pending "
        "project skill is visible with "
        "`openminion skill list --repository-root <git checkout>` "
        "and becomes visible here only after admission "
        "(`openminion skill admit --help`)."
    )


def versionless_not_found_hint(skill_id: str) -> str:
    """Generic hint for a versionless NOT_FOUND. Same no disclosure
    property as empty_list_hint: it explains the pending shape without
    confirming that this skill id exists."""
    return (
        "A versionless lookup only resolves an admitted active "
        "version. If this skill was ingested and is still pending "
        "admission, list it with "
        "`openminion skill list --repository-root <git checkout>`, "
        f"then retry with the staged hash: "
        f"`openminion skill show {_q(skill_id)} --version <version-hash>`. "
        "Admission is `openminion skill admit --help`."
    )


def ingest_next_steps(result: Mapping[str, Any]) -> list[str]:
    """Next commands after an ingest that is pending admission."""
    warnings = result.get("warnings") or []
    if "admission.pending" not in warnings:
        return []
    skill_id = str(result.get("skill_id") or "<skill-id>")
    version_hash = str(result.get("version_hash") or "<version-hash>")
    steps: list[str] = []
    repository_root = result.get("repository_root")
    if repository_root:
        steps.append(qualified_list_command(str(repository_root)))
    steps.append(show_command(skill_id, version_hash))
    steps.append(admit_command(skill_id, version_hash))
    return steps


@dataclass(frozen=True)
class SkillDiagnosis:
    state: str
    skill_id: str
    message: str
    version_hash: str | None = None
    scope: str | None = None
    repository_root: str | None = None
    next_commands: tuple[str, ...] = field(default_factory=tuple)

    @property
    def exists(self) -> bool | None:
        """True or False only when a searched view settles it. None
        means the default view alone cannot distinguish pending in a
        repository from missing, which is the F2 trap itself."""
        if self.state == "unknown_default_only":
            return None
        return self.state != "not_found_anywhere"


def _entries(payload: Mapping[str, Any] | None, key: str) -> list[Mapping[str, Any]]:
    if not payload:
        return []
    rows = payload.get(key) or []
    return [row for row in rows if isinstance(row, Mapping)]


def _find(
    payload: Mapping[str, Any] | None, skill_id: str
) -> tuple[str, Mapping[str, Any]] | None:
    for row in _entries(payload, "skills"):
        if str(row.get("skill_id")) == skill_id:
            return "admitted", row
    for row in _entries(payload, "pending_versions"):
        if str(row.get("skill_id")) == skill_id:
            return "pending", row
    return None


def diagnose(
    skill_id: str,
    *,
    default_list: Mapping[str, Any] | None = None,
    qualified_list: Mapping[str, Any] | None = None,
    repository_root: str | None = None,
) -> SkillDiagnosis:
    """Classify one skill id from list payloads already in hand.

    ``default_list`` is ``skill list --json`` output and
    ``qualified_list`` is the same command with ``--repository-root``.
    Either may be omitted; omitting the qualified view yields the
    honest unknown state instead of a false missing verdict.
    """
    found_default = _find(default_list, skill_id)
    if found_default is not None:
        kind, row = found_default
        version = str(row.get("version_hash") or "") or None
        if kind == "admitted":
            return SkillDiagnosis(
                state="admitted_visible",
                skill_id=skill_id,
                version_hash=version,
                scope=str(row.get("scope") or "") or None,
                repository_root=row.get("repository_root"),
                message="Admitted and visible in the default view; "
                "versionless lookup should resolve.",
            )
        commands = [show_command(skill_id, version)] if version else []
        if version:
            commands.append(admit_command(skill_id, version))
        return SkillDiagnosis(
            state="pending_visible_default",
            skill_id=skill_id,
            version_hash=version,
            scope=str(row.get("scope") or "") or None,
            repository_root=row.get("repository_root"),
            message="Ingested and pending admission. It is inactive "
            "until admitted, and versionless lookup will not resolve "
            "it; use the staged version hash.",
            next_commands=tuple(commands),
        )

    found_qualified = _find(qualified_list, skill_id)
    if found_qualified is not None:
        kind, row = found_qualified
        version = str(row.get("version_hash") or "") or None
        root = str(row.get("repository_root") or repository_root or "") or None
        commands: list[str] = []
        if root:
            commands.append(qualified_list_command(root))
        if version:
            commands.append(show_command(skill_id, version))
            if kind == "pending":
                commands.append(admit_command(skill_id, version))
        if kind == "pending":
            return SkillDiagnosis(
                state="pending_repository_only",
                skill_id=skill_id,
                version_hash=version,
                scope=str(row.get("scope") or "") or None,
                repository_root=root,
                message="Ingested and pending admission in this "
                "repository. The default list and versionless lookup "
                "miss it by design; that is not data loss. Inspect "
                "it with the staged version hash, then admit it.",
                next_commands=tuple(commands),
            )
        return SkillDiagnosis(
            state="admitted_repository_only",
            skill_id=skill_id,
            version_hash=version,
            scope=str(row.get("scope") or "") or None,
            repository_root=root,
            message="Admitted for this repository only. The default "
            "view covers global scope, so use the repository "
            "qualified list for this skill.",
            next_commands=tuple(commands),
        )

    if qualified_list is not None:
        return SkillDiagnosis(
            state="not_found_anywhere",
            skill_id=skill_id,
            repository_root=repository_root,
            message="Absent from both the default view and the "
            "repository qualified view. Within those two views the "
            "skill does not exist; check the skill id and the "
            "repository root, or ingest it.",
        )

    commands = (
        (qualified_list_command(repository_root),) if repository_root else ()
    )
    return SkillDiagnosis(
        state="unknown_default_only",
        skill_id=skill_id,
        repository_root=repository_root,
        message="Absent from the default view, which cannot "
        "distinguish a pending project skill from a missing one. "
        "Run the repository qualified list before concluding the "
        "ingest was lost.",
        next_commands=commands,
    )


def render(diagnosis: SkillDiagnosis) -> str:
    lines = [f"{diagnosis.skill_id}: {diagnosis.state}", diagnosis.message]
    if diagnosis.next_commands:
        lines.append("Next:")
        lines.extend(f"  {command}" for command in diagnosis.next_commands)
    return "\n".join(lines)


__all__: Sequence[str] = [
    "SkillDiagnosis",
    "admit_command",
    "diagnose",
    "empty_list_hint",
    "ingest_next_steps",
    "qualified_list_command",
    "render",
    "show_command",
    "versionless_not_found_hint",
]
