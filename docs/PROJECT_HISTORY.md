# RepoSitter project history and detailed state

This file preserves the detailed run chronology moved out of the README on 2026-12-19 so the first screen can carry the judge decision evidence. It is history and detail, not a second headline surface. Current figures live in README.md, JUDGE.md and docs/FINDINGS_CONFIRMATION_MATRIX.md.

## Example runs (in `runs/`)

- `run-00-shakedown/` — the development shakedown run (executed under
  the name `debug-scan` before the run naming settled). One real item
  from `openminion/openminion` (#759) classified end to end and recorded
  in memory.
- `probe-scan/` — a scan-only probe run against the fixed relay. It
  fetched 25 open items and correctly reported #759 as already triaged
  from the shakedown run's memory record, proving cross-run memory
  before the full example runs were made.
- `run-01-failed-chunked-relay/` — a failed run kept on purpose: every
  provider call returned HTTP 200, yet the agent died with
  `EMPTY_PROVIDER_RESPONSE`. Root cause and fix are in FINDINGS.md.
- Full example runs (fresh triage, a second run that skips everything,
  and the approval-gate proof) are added under `runs/` as they are made;
  see FINDINGS.md for the current status of each. Day 1 runs, made
  2026-11-16 after the 00:00 UTC reset: `run-01-openminion/` (issue
  #770 triaged and recorded; the proposed `bug` label held at the
  approval gate, `approval_held.json`) and `run-02-openminion/` (PR
  #771 triaged and recorded on retry; #769 and #768 classification
  failed; propose stage hit the free-tier daily cap, so no approval
  artifact there). Day 2 runs, made 2026-11-17 on the Gemini route
  (`gemini-3.6-flash`, probe passed after the credential was
  reconnected): `run-04-openminion/` classified issues #780 and #779
  cleanly on the stronger model with no prose instead of JSON failure,
  but its scan and record stages both failed on Gemini rate limiting
  (46 of 60 relay requests answered HTTP 429) and the proposed `bug`
  label for #780 held at the approval gate; `run-03-scratch/` then
  failed in its scan stage on the same rate limit (13 of 14 requests
  answered 429) and never reached the approval proof, so the scratch
  label and its read back are still to come. A finish pass later on
  2026-11-17 (Gemini probe passing cleanly at its start) completed the
  memory records: `run-05-record/` tried to record both reports and
  wrote nothing (the ops agent returned a refusal with zero tool calls
  while reporting success; FINDINGS.md F16), and `run-05b-record/` then
  recorded issue #779 with its origin noted in the record content and
  verified it by search read back; issue #780's record turned out to
  have been written by run 04's record stage before that stage failed,
  and was likewise verified by search. That pass then stopped on the
  rate limit (29 of run 05b's 35 relay requests answered 429), so the
  classification retries for #769 and #768 and the scratch approval
  proof are still to come. A further pass on 2026-11-17 switched the
  primary route to Groq (`openai/gpt-oss-120b`, free tier; the
  connector helper's JSON probe passed before the pass). The pipeline
  probe through the real configuration first hit Cloudflare's 1010
  signature refusal because the relay sent no browser user agent
  (fixed in the relay), then received real completions from Groq but
  hit the free tier's tokens-per-minute limit 13 requests in and
  stopped per the pass's stop rule, so the #769 retry and the scratch
  approval proof were not attempted on Groq either. Issue #768 has
  since been closed upstream, so its retry is moot. A throttling pass
  the same day added the relay token-bucket pacer (FINDINGS.md F18):
  the probe then ran 14 requests with zero HTTP 429, but still did
  not complete a classification (the model never made its forced tool
  call, and the classifier reply carried the F5 prose prefix). A
  finish pass later that day ran the leftovers through the classify
  path's F5 salvage: `run-06-openminion/` classified issue #769
  (bug/high, labels `bug, area:tools, platform:windows,
  priority:high`, the first three matching the maintainer's own
  labels) and its memory record reads back verbatim from the store;
  whether the salvage fired is undetermined, because a runtime
  restart killed the driver before its logs were written. The scratch
  proof in that pass then stopped on Groq's daily token budget
  (200,000 tokens for `gpt-oss-120b`; F19). The proof landed on
  2026-11-18 after the 00:00 UTC reset: `run-09-scratch/` (32 relay
  requests, zero HTTP 429) classified scratch issue #3 (docs/low),
  held the proposed `documentation` label at the approval gate,
  applied it on resume with `--approve-write`, and the label was read
  back from the GitHub API on the issue (`documentation`, updated
  2026-11-18T00:29:17Z). The record stage in run 09 hit the F16
  refusal again (0 tool calls, no memory record for #3; FINDINGS.md
  F20), so a future scratch scan will see #3 as new. Published
  2026-11-18: the project repo is
  https://github.com/Godson-droid/repositter and the dashboard is
  https://godson-droid.github.io/repositter/ (both verified by public
  read back; see FINDINGS.md).

## Current state (2026-12-18, SDK 0.1.27)

Pinned to `openminion==0.1.27`. Verified on 0.1.27: all modules
import, runtime config loads, approval gate declarations intact, unit
634 collected tests from 353 test functions passing at that dated point; closure sprint later raised the collected count to 643 (`tests/`, no network, model or
GitHub write), offline evidence verifier 28/28, live probes 108/108 across 9 clusters (multi repo GitHub scan and closed loop on live items, classify routes, Portal health shape, quorum dissent and deadline, secondary and correction, chat, endpoint security, recorded verifier; docs/LIVE_PROBES.md, runs/live-probes/proof.json), live deterministic scan fetched 25 open items from
openminion/openminion (`runs/run-0127-retest7/`), and live classify
returned a typed TriageReport for PR #1202
(`runs/run-0127-retest8/`). Record stage proof on
0.1.27 (`runs/run-0127-record-proof/`): attempt one hit the F16
refusal with zero tool calls and wrote nothing, the store read back
caught it, and attempt two in a fresh session with the memory write
tool forced landed the record for PR #1202, verified in the store.
Propose stage proof on 0.1.27 (`runs/run-0127-propose-proof/`): the
propose agent now runs alone with only the dangerous write tool,
forced, in its own session, with a restated conditions retry in a
fresh session. Groq hit its daily request cap during the first
attempt, so the proof used the wired Gemini fallback route. Attempt
one returned without a policy hold; attempt two held at
`policy_confirmation_prompt` for the `documentation` label on PR
#1202. The run was not approved or resumed, and a sentinel replacing
the GitHub write functions recorded zero write calls. Held and
resumed approval then proven on 0.1.27 in
`runs/run-0127-propose-resume-proof/` (reproducible with
`scripts/propose_resume_proof.py`): every GitHub write entry point
and the raw GitHub request function were replaced with sentinels
before the runtime started, so no real GitHub write or read was
possible. Attempt one held at `policy_confirmation_prompt` for the
`documentation` label on PR #1202 with zero mock write calls at the
gate. Approval resumed the same held thread and executed exactly
one mock write, `add_labels` for PR #1202 with `documentation`,
verified by mock read back. Raw GitHub request calls stayed zero,
6 relay requests, 206.0 seconds. Twenty two numbered findings, F1 to F22, are in
FINDINGS.md; issue 805 was filed upstream, maintainer confirmed, and fix PR 815 merged 2026-11-27 (488cfff), with a maintainer confirmed table in FINDINGS.md.
Findings confirmation is separated in
`docs/FINDINGS_CONFIRMATION_MATRIX.md`: 1 maintainer confirmed with
merged fix, 5 filed upstream without maintainer confirmation
(issues 1230, 1275, 1280, 1281 and 1304), 14 self reported with local
artifacts, and 2 historical. Portal and Gemma proof attempts (F21,
`runs/run-0127-portal-probe/proof.json`; the unauthenticated part is
reproducible with `scripts/portal_probe.py`): public health returned
HTTP 200 from gateway instance `prod-redis-tokens-28182` listing
gemma4 with session count 4 and `active_capacity`; unauthenticated
`GET /v1/models` and `POST /v1/chat/completions` for gemma4 both
returned HTTP 401 `missing_api_key` (gateway request IDs
`gw-2f7f15c8-9132-42c5-9910-1da4e8dc62de` and
`gw-c116d955-0410-4918-9a85-d1c5fb740c2c`). The operator then signed
in to Portal and created a Portal issued key. Authenticated Gemma
attempts first reached one HTTP 200 chat completion (`chatcmpl698`,
marker `718`) with empty reasoning and no usable JSON, plus HTTP 429
(marker `708735`) and HTTP 503 (marker `710`) attempts. Low token budgets returned empty reasoning. Raising the budget fixed it: at max_tokens 512 Gemma returned usable bug JSON ({"label":"bug","confidence":0.95,"reason":"crash"}, chatcmpl-264) and at max_tokens 1024 it returned usable docs JSON (chatcmpl-607), while max_tokens 128 stayed empty with finish_reason length (chatcmpl-43). Usable Gemma classification is proven in the Portal playground. The pipeline now classifies through Portal Gemma when CORTENSOR_API_KEY is set in the environment (max_tokens floored at 512, one retry at 1024 on empty reasoning), with the delegated subagent as fallback on any Portal failure; without a key the subagent route runs as before. The key is never stored in this repo, the proof, or the bundle. Earlier 429 and 503 capacity responses remain part of finding F21.
The key is not stored in this repo, the proof, or the update bundle.
