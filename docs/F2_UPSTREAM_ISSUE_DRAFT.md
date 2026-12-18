# F2 upstream issue, filed as issue 1275

Filed 2026-12-18 as
https://github.com/openminion/openminion/issues/1275 after duplicate
search. Related issue 329 is closed and issue 1159 is distinct. No maintainer confirmation of the remaining gap is claimed. Per CONTRIBUTING as recorded for
issue 1230, maintainers validate first and describe the smallest
accepted scope; offer a focused PR only after that. The filed text is
preserved below.

Reproduction was refreshed locally on openminion 0.1.27 on
2026-12-18. The older candidate text omitted `--repository-root`;
on 0.1.27 project ingest without it fails with INVALID_ARGUMENT
"project ingest requires repository_root", and a non git directory
fails with "repository_root must identify a local Git checkout".
With a git checkout it reproduces exactly as below.

Correction after maintainer review: the broad list invisibility claim
below is withdrawn. A repository qualified `skill list` exposes the
pending skill on openminion 0.1.27. The remaining narrow gap is the
default list and versionless show, validate and debug lookup returning
no skills or NOT_FOUND without pointing to the repository qualified
view or admission step. Evidence:
https://github.com/openminion/openminion/issues/1275#issuecomment-7831659403
The original filed text is preserved below as history, not as the
current claim.

---

Title: Skill ingest succeeds with admission.pending, but list shows
nothing and show returns NOT_FOUND until admission

## Summary

A successfully ingested skill is indistinguishable from a missing
one until admission completes. Ingest returns ok with a skill id and
the warning `admission.pending`, but `skill list` prints no skills
found and `skill show`, `validate` and `debug` return NOT_FOUND, the
same error as a skill that does not exist.

## Reproduction

openminion 0.1.27, fresh OPENMINION_HOME, SKILL.md inside a local git
checkout:

1. `openminion skill ingest --file SKILL.md --name triage-rubric --scope project --repository-root <git checkout> --trust trusted_local`
   returns ok true, skill_id `triage_rubric`, a version hash, and
   warnings including `admission.pending`.
2. `openminion skill list` prints "No skills found."
3. `openminion skill show triage_rubric` returns error code
   NOT_FOUND, message "Skill not found". Validate and debug behave
   the same way.

Earlier observation on the same lifecycle: reingesting as global
then fails with SKILL_SCOPE_OWNER_CONFLICT until removal, and
admission requires verification evidence plus
`--expected-active-version-hash none` for a first admission, none of
which the ingest success output explains.

## Expected

The ingested skill is visible as pending admission in list and show,
with the exact next admission command and required verification
fields. Errors distinguish missing from exists but not admitted or
not visible in this scope, for example a distinct
SKILL_NOT_ADMITTED code with remediation.

## Actual

List is empty and show, validate and debug return NOT_FOUND. A
successful ingest looks like data loss until the plugin source is
read. The full path does work once known: ingest as global, admit
with verification check, result and evidence ref. Our judge setup
script carries that path, which is how we found the gap.

## Impact

First run onboarding and judge setup stall at an invisible state.
Builders cannot tell whether ingest failed, the skill was stored
under another scope, or admission is the missing step.

## Suggested fix

Return admission state in list and show, add a pending section to
list, include the admission command in ingest success output when
`admission.pending` is present, and use a distinct error for exists
but not admitted.

Happy to send a focused PR once you confirm the smallest accepted
scope and owner surface.
