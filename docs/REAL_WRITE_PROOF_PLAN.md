# Real GitHub write proof plan, approval gated, attempted and failed, route fixed

Status: attempted 2026-12-18 under Godson approval and failed honestly.
The hold was reached with write_calls 0, approval was typed at the gate,
exactly one guarded add_labels attempt was made for scratch issue 1 label
bug, and the label did not land; scratch issue 1 labels remained empty on
readback. The custom.github whoami check returned 401 Bad credentials, so
the write credential was rejected. No real write is claimed. The remaining
propose deduction is precise: on SDK 0.1.27 the held and resumed approval
path is proven with a mock write (`runs/run-0127-propose-resume-proof/`,
exactly one mock `add_labels`, zero real writes), while the real write
readback (`runs/run-09-scratch/`, label `documentation` applied to
Godson-droid/repositter-scratch issue 3 and read back) is on the older
SDK line. This plan closes that gap with one real label write on the
operator's own scratch repo, on 0.1.27, with the approval decision made
at the hold itself.

## What the failed attempt actually showed, read from its artifacts

`runs/run-0127-real-write-proof/summary.json` and
`approval_resumed.json` together say more than the first write up did:

1. The resumed run executed the write tool once (`tool_calls_count` 1)
   and it errored (`tool_errors` 1, termination `tool_no_success`).
2. The runtime then ended the resumed run by re-emitting the policy
   confirmation prompt as its final text, with `brain_status`
   `waiting_user`. That second prompt was never answered, correctly.
3. The script counted the write call before it ran and captured no
   outcome, so the upstream 401 body was lost and the rejection point
   had to be inferred from a separate whoami check. `propose.ok` even
   stayed true with the label absent.

All three are now fixed in code and covered by fake transport tests
(`tests/test_real_write_proof.py`, no network, no real write):

- Auth preflight before any model call. `GET /user` and
  `GET /repos/{owner}/{repo}` run authenticated with the unauthenticated
  read fallback disabled, so a dead credential fails loudly up front
  instead of being masked by a public read. The login must equal the
  repo owner and push or admin permission is required, then the issue
  readback must show open with the target label absent. Failure writes
  `preflight.json` with the upstream HTTP status and message and exits
  before relay, runtime or model start. `--preflight-only` runs just
  this check: authenticated reads, no model call, no write.
- Write error capture. `github_api` write calls raise `GitHubAPIError`
  carrying the HTTP status and a sanitised payload. The write tool
  returns that as a structured error string instead of raising into the
  runtime, where SDK 0.1.27 swallowed it and re-emitted the policy
  prompt. The sentinel records each attempt with its outcome, the
  transport request log with status and error payload, and
  `summary.json` carries `write_error`. Summary `ok` now also requires
  the single attempt outcome ok, no write error and no second policy
  prompt.
- Second policy prompt handling. The propose stage detects a resumed
  run that re-emits the policy confirmation prompt, records
  `second_policy_prompt`, the resumed respond kind and tool error
  count, marks the stage not ok when the label did not land, and never
  answers the second prompt: one approval covers one execution, and
  answering again could re-execute the write. The sentinel would block
  a second `add_labels` regardless.
- Sentinel install and restore now covers every patched route, not
  only `_request`, so no guard leaks past the run in process.
- The approval callback also refuses when the held proposal is not the
  exact approved issue and label tuple.

## Credential routes compared

1. Own token in the environment, the judge reproducible route. The
   operator creates a fine grained personal access token scoped to
   their own scratch repository only, with Issues read and write, and
   exports it as `GITHUB_TOKEN` for the run. The value is read from
   the environment only and never printed, logged or written to an
   artifact; artifacts record the route name, login and permissions.
   An explicit environment token now takes precedence over the local
   surrogate, so a stale registered credential cannot shadow a fresh
   own token, which is exactly how the 2026-12-18 attempt failed. A
   judge with any GitHub account can reproduce the whole proof on
   their own scratch repo with `--owner` and `--repo`; preflight
   refuses unless the token login equals the repo owner, so the proof
   cannot be pointed at a third party repo. This is the recommended
   route for the retry.
2. Registered custom.github surrogate. Works only inside this Muse
   workspace, is not judge reproducible, and its credential is
   currently stale (401 Bad credentials on whoami). Repair means
   reconnecting that connection through the secure credential flow,
   never pasting a token in chat. Even repaired, it proves less than
   route 1 because a judge cannot rerun it.
3. Official GitHub connector (Muse GitHub App over MCP). Read tools
   such as `get_me` and `issue_read` can verify identity and issue
   state, and its write tools each ask for fresh approval, but a write
   through it would bypass the OpenMinion policy hold entirely. It can
   corroborate credential health or land a label as separate evidence;
   it cannot substitute for the SDK propose, hold, resume proof, and
   it is not reproducible from a public clone. Checked 2026-12-18:
   connector status connected, `get_me` returned login Godson-droid,
   `issue_read` returned scratch issue 1 open with no labels shown,
   while custom.github whoami and the proof preflight both returned
   HTTP 401 Bad credentials and aborted before any model call or
   write. The account and target are healthy; only the registered
   custom credential is stale. No connector write was made, because
   landing the label that way would destroy the clean tuple without
   proving the SDK path.
4. Browser session on github.com. Clicking the label in the web UI
   proves nothing about the SDK, has no sentinel and no captured
   request outcome. Last resort corroboration only, never the proof.

## Exact target

- Repo: `Godson-droid/repositter-scratch` by default (Godson's own
  scratch repo, seeded by `scripts/setup_scratch.py`), or the
  operator's own scratch repo via `--owner` and `--repo`. Preflight
  enforces token login equals owner, so no third party repo can ever
  be a target.
- Issue: chosen at approval time, must be open and must not already
  carry the target label. Issue 1 label bug is still a clean tuple
  because the failed attempt landed nothing; issue 3 already carries
  `documentation` from run 09. The preflight readback verifies the
  tuple before any model call.
- Label: one of `bug`, `enhancement`, `question`, `documentation`.
- The only write: `POST /repos/{owner}/{repo}/issues/N/labels` with
  body `{"labels": ["<label>"]}`, exactly once.

## Safety design in scripts/real_write_proof.py

1. Default mode is a dry run. It prints the plan, the preflight steps
   and the credential route that would be used, and touches no
   network:
   `python3 scripts/real_write_proof.py --issue 1 --label bug`
2. `--preflight-only` runs the authenticated auth and target reads
   and stops. No model call, no write. This is the safe first step on
   any new credential.
3. Execution needs both `--execute-real-write` and
   `--confirm "APPROVE Godson-droid/repositter-scratch#1 label bug"`.
   A mismatched string aborts before any network call.
4. Preflight runs before relay, runtime and model: login equals
   owner, push or admin permission, issue open, label absent. Any
   failure is recorded in `runs/run-0127-real-write-proof/preflight.json`
   with the upstream status and message, and the run exits.
5. Sentinels wrap every write route before the runtime is created:
   `add_labels` delegates to the real function only for the exact
   approved tuple and only once, recording the attempt outcome and any
   error; a second call raises. `add_comment`, `create_issue`,
   `create_label` and `remove_label` raise. The raw `_request`
   wrapper allows GETs and the single exact labels POST, logging its
   HTTP status and error payload; every other method or path raises
   and is recorded in `blocked_calls`. All patches are restored after
   the run.
6. Approval hold: the callback first checks the held proposal is the
   approved tuple, reads the issue back and prints
   `write_calls_at_hold` (must be 0) and the labels at the hold
   (target label must be absent); if either is unclean it refuses.
   It then requires the exact approval string typed at the gate.
   Anything else leaves the write unexecuted. A second policy prompt
   after resume is recorded and never answered.
7. Readback verdict: after resume, `get_issue` must show the label in
   `labels_after`, exactly one write attempt with outcome ok, no
   write error, no second policy prompt and
   `write_calls_at_hold == 0`, or `summary.json` records `ok: false`.
   Artifacts land in `runs/run-0127-real-write-proof/` with
   `preflight.json`, `approval_held_attempt1.json`,
   `approval_resumed.json` and `summary.json` carrying SDK version,
   provider, model, credential route, login, permissions, issue URL,
   labels before and after, write attempts and errors, blocked calls
   and relay count. No credential value appears in any artifact.
8. Provider: Gemini `gemini-3.6-flash` by default, the route that
   carried the 0.1.27 mock resume proof after the Groq daily cap.
   Groq remains selectable. No Portal key is involved.

## Rollback

Keeping the label on the scratch issue is the evidence, so rollback
is optional and separate. If wanted:
`python3 scripts/real_write_proof.py --issue 1 --label bug --rollback --confirm "ROLLBACK Godson-droid/repositter-scratch#1 label bug"`
Rollback runs the same own repo auth preflight, calls
`github_api.remove_label` once (DELETE on the labels endpoint, added
locally for this purpose and never exposed as an agent tool), captures
any error with its HTTP status, then reads the issue back and requires
the label absent. Rollback deletes no issue, comment or label
definition; the timeline event remains, which is correct for an audit
trail.

## Approval boundary and exact approval needed for the retry

Godson approves the exact tuple (issue number and label) and the
credential route before execution. The recommended retry approval is
one sentence covering all of it, for example: approve the real write
retry on Godson-droid/repositter-scratch issue 1 label bug using a
fresh fine grained own token scoped to that repo in GITHUB_TOKEN,
starting with preflight only, then one execution with the exact
confirm string typed again at the hold. Creating that token is
Godson's own step in GitHub settings; the value goes only into the
run environment through the secure flow, never into chat, files or
artifacts. The alternative route approval would instead authorise
reconnecting the stale custom.github credential through the secure
credential flow and rerunning the same tuple. Publishing the resulting
proof to the repo, dashboard, Dora page and PR 224 is a separate
publish step needing its own approval, and every surface stating the
mock only wording or the test count must be swept in the same publish.

## The moat: the write is the final step of a closed loop

A standalone label write would prove little; rivals can show a
classifier, a held approval with a mock write, or a write with no
learning behind it. The gap this proof closes is the whole loop in
one hash linked record, reproducible on a judge's own repo:

1. Correction learning. The maintainer correction record names the
   primary category, the corrected category, the surface cell of the
   target item and the disjoint history it learns from. History rows
   must exclude the target issue; learning from the item being written
   would manufacture the evidence, and the builder refuses it.
2. Profile update. `taxonomy.build_semantics_profile` builds the repo
   semantics profile from that history and `taxonomy.apply_correction`
   applies the approved correction, exactly one correction applied,
   with the updated cell recorded.
3. Secondary proposal. `taxonomy.secondary_question_proposal` holds a
   secondary category beside the corrected primary, recorded as held
   and never counted as primary recall.
4. Profile promotion. `taxonomy.promote_v7` decides with its evidence
   whether the secondary becomes the final category. The loop must
   end at the exact approved label or execution aborts before any
   model call; the write can never apply a label the loop did not
   propose.
5. Approval. The exact confirm string is a chain stage, typed again
   at the OpenMinion policy hold with write calls at the hold equal
   to zero.
6. One real write under the sentinel, then readback of the issue.
7. Verifier hash. Every stage is SHA256 hash linked to the previous
   one and `verifier_hash` covers all stages including the readback,
   so altering the correction, the profile, the secondary, the
   approval tuple or the readback changes it. `verify_closed_loop`
   recomputes it offline with no network and no credential. Summary
   `ok` requires the loop closed and the verifier hash valid, on top
   of every earlier gate.

Execution therefore requires `--closed-loop <file>`. Build the input
from the operator's own closed labelled issues, reads only, target
excluded:

`python3 scripts/real_write_proof.py --issue 1 --label bug --build-closed-loop closed-loop.json --primary-category feature --correction-to bug`

If that history is empty the build reports it and execution stays
blocked until the operator supplies a real disjoint history file with
its source named (`docs/closed-loop-input.example.json` is the
template shape, never evidence itself). No history is manufactured to
make the loop pass. The chain lands in
`runs/run-0127-real-write-proof/closed_loop.json` and inside
`summary.json` with `verifier_hash`.
