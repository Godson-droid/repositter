# F2 docs only upstream PR pack

Status: PR ready, not opened by this pack. Parent browser opens the PR.

Fork: `Godson-droid/openminion`
Branch: `docs/pending-skill-guidance`
Base: `openminion/openminion` `dev` at
`fb0095b2c3c16c1129d11cbdfccad038e8a4d35d`
Title: `docs(skill): document pending project skill lookup`
Refs: #1275. Do not use a closing keyword; the issue stays open for
maintainer release verification if the docs land.

## Scope

Maintainer accepted docs only scope for the narrowed F2 remainder.
This pack changes no visibility, admission, storage, CLI, or runtime
semantics. It documents that:

- ingest stages a pending version and returns the ID and hash to save;
- project pending versions appear in the repository qualified list
  under `pending_versions`, while the default list can be empty;
- versionless `show`, `validate`, and `debug` resolve only an active
  admitted version and can return `NOT_FOUND` while pending;
- explicit `--version RETURNED_VERSION` inspects the staged version;
- admission is a separate exact version operator action, with
  `--expected-active-version-hash none` for first admission;
- pending versions remain inactive and non selectable.

## Exact diff

Two new files, 101 insertions, no deletions:

- `docs/tools/skills.md`, 80 lines: pending project skill guidance,
  admission command, verification note, and troubleshooting table.
- `tests/skill/test_pending_skill_docs.py`, 21 lines: focused docs
  test asserting the guidance keeps the repository qualified list,
  `pending_versions`, explicit version lookup, admission, and non
  selectable pending state.

Patch prepared at
`~/workspace/proactivity/f2-docs-pr/f2-docs-only.patch`, SHA256
`391e436fa6b2af35a3f086a66bd8b5800c42e9de64f46977f09889cf1d7011d2`.

## Validation

- `pytest -q -p no:cacheprovider tests/skill/test_pending_skill_docs.py`
  passed, 1 test.
- `git diff --check` passed.
- Commands were checked against the `dev` CLI registration for
  `skill ingest`, `list`, `show`, `validate`, `debug`, and `admit`.

## PR body

```markdown
Refs #1275

- add pending project skill guidance in `docs/tools/skills.md`
- document repository qualified list and `pending_versions`
- document explicit version lookup while pending
- document exact version admission and non selectable pending state
- add focused docs test

Validation
- `pytest -q -p no:cacheprovider tests/skill/test_pending_skill_docs.py`
- `git diff --check`

Self review: docs and docs test only. No visibility, admission,
storage, CLI, or runtime semantics change. The broad list invisibility
claim from the original report remains withdrawn; this documents the
narrowed guidance gap only.
```
