# F2 patch pack: pending skill guidance

Status: local only. Nothing in this pack has been filed, published or
sent upstream, and no maintainer confirmation is claimed. Issue 1275
remains the filed record; maintainer review already narrowed F2 and
the broad list invisibility claim stays withdrawn. This pack prepares
the smallest fix for the remaining narrow gap so it can be offered if
the maintainer accepts that scope.

## The remaining gap, reproduced 2026-12-18 on openminion 0.1.27

Fresh OPENMINION_HOME, SKILL.md inside a git checkout:

1. `skill ingest --scope project --repository-root <checkout>` returns
   ok, a version hash, warning `admission.pending` and the repository
   root. It does not say what to run next.
2. Default `skill list` prints `No skills found.` and
   `skill list --json` returns empty skills and pending versions.
3. Repository qualified `skill list --repository-root <checkout>`
   shows the skill as pending admission with the full hash. This is
   the maintainer correction and it is correct.
4. Versionless `skill show`, `validate` and `debug` each return
   NOT_FOUND, message `Skill not found`, details skill id and null
   version hash. None of them mentions the qualified view, the staged
   hash or admission.
5. `skill show <id> --version <hash>` works, so the data was never
   lost. The failure is purely that the default surfaces do not point
   at the view that works.

Root cause in the installed 0.1.27 source: the scope clause in
`modules/skill/storage/pending_versions.py` only includes project
skills when a repository root is supplied, and the versionless store
lookup in `modules/skill/storage/store.py` only resolves the active
version. Both behaviours are defensible. The CLI layer in
`cli/commands/skill.py` simply never explains them.

## Proposed upstream change, one file, additive only

Patch file: `docs/f2_skill_guidance.patch`, against
`openminion/cli/commands/skill.py` as installed from openminion
0.1.27. Adjust the path prefix to the maintainer tree layout before
applying. It changes no visibility, admission or storage semantics:

1. Ingest: when `admission.pending` is in the warnings, the result
   gains `next_steps` with the repository qualified list command, the
   versioned show command and `skill admit --help`.
2. List: an empty result gains a hint, as a second text line and as a
   `hint` field in JSON, explaining that the default view covers
   global scope and naming the qualified command and admission.
3. Show, validate, debug: a versionless NOT_FOUND gains
   `details.hint` with the same guidance. Error code and message are
   unchanged, so existing consumers matching on them keep working.
4. The hints are generic. They never confirm that a given skill id
   exists: a never ingested id receives the identical hint, verified
   in the proof run below. There is no existence oracle and no new
   disclosure of project scope contents.

Deliberately out of scope: making pending skills model visible,
changing scope clauses, a new SKILL_NOT_ADMITTED error code, and any
change to admission verification requirements. Those are maintainer
design decisions, not needed to close the guidance gap.

## Proof, local, 2026-12-18

1. The patch applies cleanly with `patch -p1` to a pristine copy of
   the installed 0.1.27 file and the result matches the tested file
   byte for byte. The patched file compiles.
2. The patched package was run from a scratch copy with a fresh home
   and a fresh git checkout. Ingest returned `next_steps`; default
   list printed the hint in text and JSON; versionless show returned
   NOT_FOUND with `details.hint`; a never ingested id returned the
   identical hint shape; the qualified list output was unchanged.
3. RepoSitter side, `repositter/skill_guidance.py` implements the same
   diagnosis over list payloads the operator already holds, including
   the honest unknown state when only the default view was run.
   `tests/test_skill_guidance.py` covers pending in repository only,
   pending in default view, admitted in each view, absent from both,
   unknown from default only, ingest next steps, placeholder
   verification fields, shell quoting and malformed payloads:
   12 tests passing at pack time.

## Suggested maintainer comment, if Godson approves sending it

> Thanks for the correction; the repository qualified list does expose
> the pending skill on 0.1.27 and the broad claim is withdrawn. The
> remaining gap is guidance only: default list and versionless show,
> validate and debug still return empty or NOT_FOUND without naming
> the qualified view or admission. I have a one file additive patch
> ready for that scope: ingest gains next_steps when admission is
> pending, an empty list gains a hint, and a versionless NOT_FOUND
> gains details.hint, with code and message unchanged and no
> existence disclosure. Happy to send it as a focused PR if that is
> the smallest scope you want, or to adjust the wording to your
> preference.

## Findings audit behind this choice

Ranked by findings criterion impact against closability without an
external write. Full status per finding stays in
`docs/FINDINGS_CONFIRMATION_MATRIX.md`.

| Finding | Verdict |
| --- | --- |
| F2 pending skill guidance | Chosen. Only filed finding with a narrow, maintainer narrowed remainder that a one file additive patch closes. |
| F9 memctl | Already maintainer confirmed with merged fix. Nothing to add locally except release verification, which is maintainer side. |
| Issue 1230 tool name leak | Filed and engaged, investigation explicitly held maintainer side. A local patch would contradict that hold. |
| F1 bracketed IPv6 NO_PROXY | Strong second candidate. The workaround in run.py clobbers the whole bypass list instead of removing only bracketed entries, and the error names a port, not the variable. Closable locally with a preserving normalizer and tests; upstream error clarity belongs to httpx as much as the SDK. |
| F6 memory.write confirmation | Already closed locally by the declarative auto rule in config. Remaining gap is tool help discoverability, documentation only. |
| F7 memory key rewriting | Already absorbed locally by content and slug census matching. Remaining gap is documenting normalization on the tool. |
| F11 cwd anchored config | Already absorbed by judge setup regeneration per clone. Upstream change is a config design decision. |
| F16 and F20 silent no op | Already closed locally by store read back as the record verdict. Upstream success semantics are a design decision. |
| F5, F12, F13, F19, F21, F22 | Absorbed locally by salvage, label filtering, isolated record agent, pacer and Portal retry contract. No small upstream patch. |
| F3, F4, F8, F10, F17, F18 | Provider and runtime behaviour. Workarounds are in production locally; upstream fixes are larger than a guidance patch. |
| F14, F15 | Historical. No action. |
