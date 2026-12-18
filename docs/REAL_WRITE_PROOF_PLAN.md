# Real GitHub write proof plan, approval gated, attempted and failed

Status: attempted 2026-12-18 under Godson approval and failed honestly.
The hold was reached with write_calls 0, approval was typed at the gate,
exactly one guarded add_labels attempt was made for scratch issue 1 label
bug, and the label did not land; scratch issue 1 labels remained empty on
readback. The custom.github whoami check returned 401 Bad credentials, so
the write credential was rejected. Capture limitation: the attempt did
not preserve the upstream HTTP error body, so the precise rejection point
inside the guarded call is inferred from the 401 whoami and empty readback,
not directly captured. No real write is claimed. The remaining propose
deduction is precise: on SDK
0.1.27 the held and resumed approval path is proven with a mock write
(`runs/run-0127-propose-resume-proof/`, exactly one mock `add_labels`,
zero real writes), while the real write readback
(`runs/run-09-scratch/`, label `documentation` applied to
Godson-droid/repositter-scratch issue 3 and read back) is on the older
SDK line. This plan closes that gap with one real label write on
Godson's own scratch repo, on 0.1.27, with the approval decision made
at the hold itself.

## Exact target

- Repo: `Godson-droid/repositter-scratch` (Godson's own scratch repo,
  seeded by `scripts/setup_scratch.py`). No third party repo is ever
  a target; the script hardcodes owner and repo.
- Issue: chosen at approval time, must be open and must not already
  carry the target label. Issue 3 already carries `documentation`
  from run 09, so it is not reusable for that label. A clean tuple is
  an open scratch issue without the chosen label, verified by the
  preflight readback before any model call.
- Label: one of `bug`, `enhancement`, `question`, `documentation`.
- The only write: `POST /repos/Godson-droid/repositter-scratch/issues/N/labels`
  with body `{"labels": ["<label>"]}`, exactly once.

## Safety design in scripts/real_write_proof.py

1. Default mode is a dry run. It prints the plan and touches no
   network:
   `python3 scripts/real_write_proof.py --issue N --label documentation`
2. Execution needs both `--execute-real-write` and
   `--confirm "APPROVE Godson-droid/repositter-scratch#N label documentation"`.
   A mismatched string aborts before any network call.
3. Preflight readback: `get_issue` must show the issue open and the
   label absent, or the run aborts before the runtime starts.
4. Sentinels wrap every write route before the runtime is created:
   `add_labels` delegates to the real function only for the exact
   approved tuple and only once; a second call raises.
   `add_comment`, `create_issue`, `create_label` and `remove_label`
   raise. The raw `_request` wrapper allows GETs and the single exact
   labels POST; every other method or path raises and is recorded in
   `blocked_calls`.
5. Approval hold: `_propose_write` now accepts a callable
   `approve_write`, invoked at the policy hold with the held proposal.
   The callback first reads the issue back and prints
   `write_calls_at_hold` (must be 0) and the labels at the hold
   (target label must be absent); if either is unclean it refuses.
   It then requires the exact approval string typed at the gate.
   Anything else leaves the write unexecuted.
6. Readback verdict: after resume, `get_issue` must show the label in
   `labels_after`, `len(write_calls) == 1`, and
   `write_calls_at_hold == 0`, or `summary.json` records `ok: false`.
   Artifacts land in `runs/run-0127-real-write-proof/` with
   `approval_held_attempt1.json`, `approval_resumed.json` and
   `summary.json` carrying SDK version, provider, model, issue URL,
   labels before and after, blocked calls and relay count.
7. Provider: Gemini `gemini-3.6-flash` by default, the route that
   carried the 0.1.27 mock resume proof after the Groq daily cap.
   Groq remains selectable. No Portal key is involved.

## Rollback

Keeping the label on the scratch issue is the evidence, so rollback
is optional and separate. If wanted:
`python3 scripts/real_write_proof.py --issue N --label documentation --rollback --confirm "ROLLBACK Godson-droid/repositter-scratch#N label documentation"`
This calls `github_api.remove_label` once (DELETE on the labels
endpoint, added locally for this purpose and never exposed as an
agent tool), then reads the issue back and requires the label absent.
Rollback deletes no issue, comment or label definition; the timeline
event remains, which is correct for an audit trail.

## Approval boundary

Godson approves the exact tuple (issue number and label) before
execution. The operator then passes the confirm string and types the
same string at the hold. Publishing the resulting proof to the repo,
dashboard, Dora page and PR 224 is a separate publish step needing
its own approval, and every surface stating the mock only wording or
the test count must be swept in the same publish.
