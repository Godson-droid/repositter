# Upstream issue filed as issue 1275

Title: Skill ingest succeeds but list, show, validate and debug report NOT_FOUND until admission

Source finding: F2 in FINDINGS.md. Filed 2026-12-18 as
https://github.com/openminion/openminion/issues/1275 after duplicate
search; related issue 329 is closed and issue 1159 is distinct.
Reproduced on openminion 0.1.27 with a git checkout as repository
root; filed text in docs/F2_UPSTREAM_ISSUE_DRAFT.md, confirmation
status in docs/FINDINGS_CONFIRMATION_MATRIX.md. No maintainer
confirmation is claimed.

Correction after maintainer review: the broad list invisibility claim
below is withdrawn. A repository qualified `skill list` exposes the
pending skill on openminion 0.1.27. The remaining narrow gap is the
default list and versionless show, validate and debug lookup returning
no skills or NOT_FOUND without pointing to the repository qualified
view or admission step. Evidence:
https://github.com/openminion/openminion/issues/1275#issuecomment-7831659403
The original filed text is preserved below as history, not as the
current claim.

## Reproduction

With openminion 0.1.27 and a fresh project home:

1. Run `openminion skill ingest --file SKILL.md --name triage-rubric --scope project --repository-root <git checkout> --trust trusted_local`. On 0.1.27 project ingest without repository root fails INVALID_ARGUMENT, and a non git directory is refused.
2. Observe success, a skill id, a version hash and warning `admission.pending`.
3. Run `openminion skill list`.
4. Run `openminion skill show`, `validate` and `debug` for the returned id.

## Expected

The ingested skill is visible as pending admission, with the exact next
admission command and required verification fields. Errors distinguish
missing from exists but not admitted or not visible in this scope.

## Actual

List prints no skills found. Show, validate and debug return NOT_FOUND,
the same error as a skill that does not exist. Reingesting as global then
fails with SKILL_SCOPE_OWNER_CONFLICT until removal. Admission also needs
verification evidence and expected active version hash none for a first
admission, none of which ingest success explains.

## Impact

A successful ingest is indistinguishable from data loss until source is
read. Judge setup and first run onboarding stall at an invisible state.

## Suggested fix

Return admission state in list and show, add a pending section to list,
and use a distinct error such as SKILL_NOT_ADMITTED with remediation.
