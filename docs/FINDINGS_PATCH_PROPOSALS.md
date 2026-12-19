# Findings patch proposals, maintainer ready

Prepared 2026-12-18 against openminion 0.1.27 as installed in `.venv`,
corrected 2026-12-19 for later filings. This document proposes patches.
The proposals themselves were not filed as pull requests, and it claims
no maintainer confirmation beyond
`docs/FINDINGS_CONFIRMATION_MATRIX.md`. Per the contribution flow
recorded for issue 1230, a focused pull request should only be offered
after a maintainer confirms the smallest accepted scope. File paths
below are the installed package layout; the upstream source tree may
prefix them.

Reproduction commands, both offline with no model, credential or
network send:

```text
.venv/bin/python scripts/f2_pending_skill_repro.py
.venv/bin/python scripts/findings_local_probes.py
```

## F2 narrowed, issue 1275: default list and versionless lookup

### Reproduced 2026-12-18

The repro script encodes 8 checks. Its first run passed 7 of 7
before the validate and debug checks were added; validate and debug
versionless NOT_FOUND were reproduced separately the same day and are
recorded in `docs/F2_PATCH_PACK.md`, which also carries the actual
one file patch, applied and run from a scratch copy. That pack is
the primary F2 patch artifact. The catalog sketch below is the
rejected alternative, because it would confirm existence where the
pack generic hint does not.

Project scope, fresh home, skill file inside a git checkout:

| Step | Result |
| --- | --- |
| `skill ingest --scope project --repository-root <repo>` | ok true, warnings include `admission.pending` |
| `skill list` (default) | `No skills found.` and nothing else |
| `skill list --repository-root <repo>` | pending skill shown as pending admission |
| `skill show <id>` versionless | NOT_FOUND, "Skill not found", details only skill id and null version |
| `skill validate <id>` and `skill debug <id>` versionless | NOT_FOUND |
| `skill show <id> --version <hash>` | succeeds |
| `skill show no_such_skill` | identical code and message to the pending case |

Global scope control, same script: the default list does expose the
pending skill, so the default list gap is specific to project scope.
Versionless show still returns the identical NOT_FOUND for a global
pending skill, so the lookup gap applies to any pending skill. That
split is the precise current claim. The broad claim that an ingested
skill is invisible in `skill list` until admitted stays withdrawn.

### Root cause in 0.1.27

1. `modules/skill/storage/pending_versions.py`,
   `skill_scope_clauses`: global scope is always visible, agent scope
   needs a matching agent id, project scope needs a matching
   repository root. The default list passes no repository root, so a
   project skill is filtered out by design. Scope isolation is not
   the defect. The defect is that the empty result and the ingest
   success output never name the qualified view.
2. `modules/skill/storage/store.py`, `get_skill_package`: a
   versionless lookup resolves the active version, with a legacy
   fallback only when no admission row exists. A pending skill has an
   admission row and no active version, so the query returns no row.
3. `modules/skill/runtime/skill/catalog.py`, `get_skill`: no row
   becomes NOT_FOUND "Skill not found" with no admission state, even
   though `get_skill_owner` and the lifecycle facts in the same
   module can already report scope, repository root and pending
   admission count.
4. `cli/commands/skill.py`, `_run_skill_ingest` and
   `_run_skill_list`: ingest returns warnings with no next step, and
   an empty default list prints one line with no hint. The show help
   text does say the version is required while pending, but the error
   itself does not.

### Proposed smallest patch, CLI and error detail only

No change to scope isolation, admission rules or model visibility.

1. Ingest success: when warnings contain `admission.pending`, add a
   `next_steps` list naming the qualified list command for project
   scope and `skill admit --help` for every scope.
2. Empty default list: keep `No skills found.` and add one hint line
   saying project scoped skills are listed with `--repository-root`.
   The hint is unconditional on an empty default list, so it reveals
   nothing about whether such a skill exists. The JSON form gains an
   additive `hint` field in the same case.
3. Versionless lookup of a pending skill: keep the NOT_FOUND code for
   compatibility, but distinguish the case in message and details,
   for example message "Skill exists but no version is admitted yet;
   pass --version <hash> or admit it first" with details carrying
   `admission_state: pending`, the pending version hashes and, for
   project scope, the repository root. A genuinely missing skill
   keeps the current message and details. If maintainers prefer a
   distinct code such as SKILL_NOT_ADMITTED, that is a one line change
   at the same seam; compatibility is their call, not assumed here.

Sketch at the catalog seam:

```python
def get_skill(self, skill_id, version_hash=None):
    payload = self.store.get_skill_package(
        skill_id=skill_id, version_hash=version_hash
    )
    if payload is None:
        if version_hash is None:
            facts = self.store.get_skill_lifecycle_facts(skill_id=skill_id)
            if facts.get("pending_admission_count"):
                raise SkillError(
                    "NOT_FOUND",
                    "Skill exists but no version is admitted yet; "
                    "pass --version <hash> or admit it first",
                    {
                        "skill_id": skill_id,
                        "version_hash": None,
                        "admission_state": "pending",
                        "repository_root": facts.get("repository_root"),
                    },
                )
        raise SkillError(
            "NOT_FOUND", "Skill not found",
            {"skill_id": skill_id, "version_hash": version_hash},
        )
    return SkillPackage.from_dict(payload)
```

Callers that catch NOT_FOUND keep working. Callers that read the
message or details gain the distinction. Internal runtime visibility
in `get_runtime_skill` is deliberately untouched: a model facing
lookup should keep returning plain NOT_FOUND for a skill it may not
see. If maintainers judge that `get_skill` is also model facing, the
same enrichment belongs in the CLI handlers for show, validate and
debug instead, using `get_skill_owner` plus
`list_pending_skill_versions` with the owner repository root.

### Tests to add upstream

1. Project ingest then default list: empty result carries the
   repository root hint in text and JSON forms.
2. Project ingest then qualified list: pending row still shown,
   unchanged.
3. Global ingest then default list: pending row shown, unchanged.
4. Versionless show, validate and debug on a pending skill in each
   scope: NOT_FOUND with admission state pending in details.
5. Versionless show on a missing skill: current message and details,
   no admission state.
6. Versioned show on a pending skill: succeeds, unchanged.
7. Admitted skill versionless show and default list: unchanged.
8. Ingest output with admission pending carries next steps; ingest
   output without it does not.

RepoSitter side guard already present: `scripts/judge_setup.py`
ingests as global and admits with verification evidence, and
`scripts/f2_pending_skill_repro.py` fails loudly if SDK behaviour
changes under the pin.

## F1: bracketed IPv6 NO_PROXY entry, error names the wrong layer

Reproduced 2026-12-18 by `scripts/findings_local_probes.py`:
constructing `httpx.Client(trust_env=True)` with
`NO_PROXY=localhost,127.0.0.1,[::1]` raises
`InvalidURL: Invalid port: ':1]'`. The message names neither NO_PROXY
nor the bracketed entry, and curl accepts the same environment, so
the failure reads as an SDK or provider config fault.

Root cause seam: `modules/llm/providers/transport/client.py`,
`ProviderHTTPClient._get_client` constructs the client outside the
error translation in `urlopen`, so the raw httpx error propagates.

Proposed smallest patch: translate construction failure into an error
that names the likely cause, without mutating the environment.

```python
def _get_client(self):
    with self._lock:
        if self._client is None:
            try:
                self._client = httpx.Client(
                    follow_redirects=True, trust_env=True
                )
            except httpx.InvalidURL as exc:
                raise urllib_error.URLError(
                    "proxy environment could not be parsed "
                    f"({exc}); check NO_PROXY for bracketed IPv6 "
                    "entries such as [::1], which httpx rejects"
                ) from exc
        return self._client
```

Tests: bracketed entry raises the translated error naming NO_PROXY;
clean NO_PROXY constructs normally; no proxy environment constructs
normally. A doctor check for bracketed NO_PROXY entries would be a
welcome second step, not part of the smallest patch. RepoSitter side
guard already present: `run.py` normalizes the bypass list before
anything imports the SDK.

## F7: memory key canonicalization is silent in the tool contract

Reproduced 2026-12-18: `MemoryWriteArgs` with key
`triaged:openminion/openminion#759` stores
`fact:triaged_openminion_openminion_759`. On 0.1.27 the write result
does return the canonical key in `data.key`, which closes half of the
original finding. The remaining gap is the argument description,
"Stable normalized key such as fact:user_email", which never says a
nonconforming key is rewritten rather than stored as given, so
matching logic written against the requested key still breaks
silently at authoring time.

Proposed smallest patch, documentation only in
`tools/memory/plugin.py`: extend the key description with one
sentence, for example "A key outside the normalized form is
canonicalized before storage; the stored key is returned in
data.key and is the key to match on." Test: description mentions
canonicalization, and the existing canonicalization cases keep their
exact outputs. No behaviour change.

## F10 and F6: defaults and discoverability, no defect claim

Probed 2026-12-18: chat turn cap default 90 seconds, brain turn cap
300 seconds, provider request timeout default 60 seconds in the
provider config defaults. Whether 90 and 60 are hostile depends on
the route; free tier hosted models exceeded them in RepoSitter runs.
Proposal is documentation and doctor surface only: state the defaults
where provider setup is documented, and have doctor warn when a
provider timeout sits below the chat turn cap. No default change is
proposed without maintainer appetite and route data.

F6 probed 2026-12-18: `memory.write` registers as WRITE_SAFE, not
dangerous, not idempotent, which is the combination the default
require_confirm policy pauses on. The declarative auto rule works.
Proposal is one documentation line where action policy is described:
an autonomous agent that writes memory needs an auto rule for
`memory.write`, with the exact rule shape. No policy change proposed;
pausing on an undeclared write is the safe default.

## Audit of all 22 findings for local provability

| Finding | Class on 2026-12-18 | Next step |
| --- | --- | --- |
| F1 NO_PROXY IPv6 | Reprobed locally, patch proposed above | Offer only after maintainer scope |
| F2 pending skill views | Reprobed locally, narrowed, filed as 1275, patch proposed above | Await maintainer scope on 1275 |
| F3 chunked relay empty response | Artifact only, needs provider shaped traffic | No new claim; buffered relay stands |
| F4 telemetry omits debug content | Narrowed by probe: policy keeps structural fields, producer emits usage only | Patch ready: add finish reason, tool call count, output byte count and empty recovery flag to llm.call.completed and llm.response emits, no bodies |
| F5 typed output fragility | Narrowed by probe: prose prefix with complete JSON now recovers, incomplete JSON still raises | Salvage and field enumeration stand; no upstream patch proposed |
| F6 memory write confirmation | Spec probed locally, docs proposal above | Documentation only |
| F7 memory key rewrite | Reprobed locally, docs patch proposed above | Documentation only |
| F8 internal request multiplication | Relay log artifact; llm.call.completed already carries purpose per call | Patch ready with F4: aggregate purpose counts into result stats so internal versus visible calls are visible without a relay |
| F9 memctl memory.yaml | Maintainer confirmed, fix merged in PR 815 | Release verification is maintainer side |
| F10 timeout defaults | Values probed locally, docs proposal above | Documentation and doctor only |
| F11 cwd anchored config | Workaround in judge setup | No patch proposed |
| F12 label vocabulary drift | Model observation, not an SDK defect | Portal route filters labels |
| F13 repeated batch guard | Source confirms guard text exists | Isolated record agent stands |
| F14 smaller observations | Historical | Kept dated |
| F15 provider economics switch | Historical | Kept dated |
| F16 silent no op success | Artifact, needs a model run | Store read back stands |
| F17 Groq minute limit | Provider artifact | Pacer stands |
| F18 relay pacing | Measured live, unit tested | No upstream claim |
| F19 compound: daily token wall, search not census, invented tool mechanism | Invented tool mechanism component filed as 1230, not the whole F19 finding, narrowed, maintainer side | No reconstruction, no paid rerun |
| F20 false ok summary | Fixed RepoSitter side by store verification | No upstream claim |
| F21 Gemma reasoning floor | Portal artifact, key gated | Floor enforced in code |
| F22 Portal classify failure shapes | Stub labelled proof plus F21 evidence | No key claimed in this environment |

## External boundary

No proposal in this document has been opened as a pull request.
Issues 805, 1230, 1275, 1280, 1281 and 1304 keep exactly the status in the
confirmation matrix. F7 was later filed as issue 1280 and F4/F8 as
issue 1281. The next external steps are maintainer scope decisions;
F1 should not be filed without a duplicate search and explicit approval.
