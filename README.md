# RepoSitter

A GitHub issue and pull request triage agent built on the OpenMinion 0.1
Python SDK, written for Cortensor Hackathon #5.

RepoSitter watches a configured GitHub repository. On each run it fetches
the open issues and PRs, skips anything it has already triaged in an
earlier run (using the SDK's persistent memory), classifies each new item
through Cortensor Portal Gemma when a Portal key is set, else a delegated subagent, and saves a typed triage report: category,
priority, a short summary, suggested labels, and a suggested next action.
Any write back to GitHub (applying a label, posting a comment) is gated
behind the SDK's permissions flow and only executes after an explicit
human approval on the paused run thread.

**Judges start here:** [JUDGE.md](JUDGE.md) verifies every headline claim offline, then runs RepoSitter with your own Groq key in one setup command. Demo video: https://youtu.be/-1R9VBXWsZA. Hosted classify dated calls: 9.965s smoke 18 Dec 2026, 5.68s classify and 15.933s quorum 19 Dec 2026, different calls, Portal hedged out each time, no hosted Portal success claimed. Quorum ceiling 90 seconds, grace 15 seconds after first answered vote.

![RepoSitter proof at a glance](https://raw.githubusercontent.com/Godson-droid/repositter/329e4c011ed91d4ed16dfa76e7c2cba925a06516/docs/assets/proof-at-a-glance.png)

![The closed loop](docs/assets/closed-loop.png)

Visuals index: [docs/VISUALS.md](docs/VISUALS.md) (dashboard screenshots,
findings matrix, hosted classify hedge). Market, proposed pricing and the
15 minute maintainer pilot, with zero external users stated plainly:
[docs/MARKET_AND_PRICING.md](docs/MARKET_AND_PRICING.md). Review deductions, closed and unclosable: [docs/REVIEW_DEDUCTIONS_CLOSURE.md](docs/REVIEW_DEDUCTIONS_CLOSURE.md). Real write landed 19 Dec 2026: approved `bug` label on [scratch issue 1](https://github.com/Godson-droid/repositter-scratch/issues/1) after the policy hold, event 39928911846, [docs/REAL_WRITE_LANDED.md](docs/REAL_WRITE_LANDED.md). CKB testnet anchor (testnet only, not mainnet, not Aevum): tx 0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, [docs/TESTNET_ANCHOR.md](docs/TESTNET_ANCHOR.md).

## How a run works

1. **Scan** (deterministic by default since the 0.1.27 retest). The
   orchestrator fetches the target repo's open issues and PRs and reads
   the persistent memory store directly for items triaged in earlier
   runs, then reports which items are new and which are already done.
   The original agent scan (rubric skill via `skill.get`, custom
   `fetch_open_items` tool, memory search, typed `ScanReport`) remains
   available with `--agent-scan`; it is opt in because tool names in
   agent instructions leaked into the SDK internal structured decision
   calls and Groq rejected those requests (FINDINGS.md update
   2026-12-16).
2. **Classify** (Portal Gemma first, delegated subagent fallback).
   With `CORTENSOR_API_KEY` set, each new item goes to the Portal
   gateway model alias `gemma4` at max_tokens 512 or more (the F21
   reasoning floor), retrying once at 1024 on empty reasoning. Any
   Portal failure (429/503 capacity, transport, unusable JSON) falls
   back to the bounded classifier subagent created with the SDK's
   `subagent()` API. Both routes carry the rubric and return a typed
   `TriageReport` (Pydantic-validated, identity restamped from the
   fetch, labels filtered to the rubric vocabulary). Reports are
   saved as JSON artifacts plus a readable `reports.md`, and the
   classify log records which route produced each report.
3. **Record** (agent run). An operations agent writes one memory record
   per report (`memory.write`, fact records keyed
   `triaged:<owner>/<repo>#<number>`), so the next run skips those items.
   Memory writes are set to auto-approve in the action policy; GitHub
   writes are not.
4. **Propose** (approval gate). The same operations agent is asked to
   apply the top report's first suggested label via the custom
   `propose_github_write` tool, which is declared `dangerous=True`. The
   policy engine pauses the run for confirmation. Without approval
   nothing is written; with `--approve-write` the run resumes on the
   same thread with "yes" and the label is applied and verified by an
   API read-back. In the example runs this stage only ever targets a
   scratch repo owned by the author, never a third-party repo.

Every run writes its artifacts to `runs/<run-name>/`: `summary.json`
(stage outcomes and the relay request count), `scan.json`,
`scan_result.json`, `reports/*.json`, `reports.md`,
`record_result.json`, and `approval_held.json` / `approval_resumed.json`
when the propose stage runs.

## Setup

Requirements: Python 3.11+, a Groq API key (free tier is enough), and
network access to `api.github.com` and `api.groq.com`.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/verify_all.py   # timed: 3 proof runs, evidence x3, matrix, hashes, tests
# uv equivalent: uv sync --group dev && uv run python scripts/verify_all.py
export GROQ_API_KEY=your_key_here
.venv/bin/python scripts/judge_setup.py --provider groq
.venv/bin/python run.py --run-name judge-01 --max-items 1 --no-propose
```

`judge_setup.py` generates the OpenMinion config if needed, merges
`config/agents.example.json`, admits the rubric skill, and runs doctor.
On a public clone the loopback relay reads `GROQ_API_KEY` from the
environment; Gemini and OpenRouter use `GEMINI_API_KEY` and
`OPENROUTER_API_KEY` with the matching `--provider`. The author machine
can still use its credential surrogate when no environment key is set.
Public target repos need no GitHub credential for reads. `--no-propose`
keeps a first judge run read only on GitHub.

## Running

```bash
.venv/bin/python run.py --run-name run-01 --max-items 3
```

Options: `--target owner/repo`, `--max-items N`, `--model <id>`,
`--classify-route auto|portal|subagent`, `--portal-max-tokens N`,
`--no-propose` (skip the approval-gate stage), `--no-skill`,
`--agent-scan` (original agent scan instead of deterministic scan),
`--approve-write` (approve the held GitHub write so it executes; only
ever use this against a repo you own).

Useful diagnostics:

```bash
.venv/bin/python scripts/scan_probe.py     # scan stage only: what is new vs already triaged
OPENMINION_HOME=$PWD .venv/bin/openminion doctor   # config/storage/provider health
.venv/bin/python scripts/setup_scratch.py  # create + seed the author's scratch repo for gate tests
```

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
634 collected tests from 353 test functions passing (`tests/`, no network, model or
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
merged fix, 4 filed upstream without maintainer confirmation
(issues 1230, 1275, 1280 and 1281), 15 self reported with local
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

## Building blocks exercised

Agent execution with typed outputs, Portal Gemma as the primary
classify route when its environment key is set, bounded subagent
fallback, and Groq, Gemini and OpenRouter routes for the agent and
quorum paths,
custom `@tool` functions, the built-in skill tools with an
ingested and admitted skill, persistent memory (`memory.search` /
`memory.write`), bounded subagent delegation for classification,
sessions (fresh session per run; memory, not session context, carries
state between runs), the permissions/policy engine (auto-approved
memory writes, confirmation-gated dangerous GitHub writes, thread
resume), and diagnostics (`openminion doctor`, run IDs, telemetry).
Details and evidence are in FINDINGS.md.

## Honest limitations

- The free model sometimes wraps its JSON in prose; the orchestrator
  salvages the first balanced JSON object and re-stamps the identity
  fields (number, kind, title) from the fetch, which it owns. Salvaged
  reports are marked in the run's classify log.
- The classifier occasionally suggests labels outside the rubric
  vocabulary (run 0 suggested `rate-limit`, `retry`, `provider`). The
  reports are artifacts for a human maintainer, not auto-applied.
- One agent run costs far more model requests than its visible tool
  calls (runtime-internal helper calls). On OpenRouter's
  50-requests/day free tier that made RepoSitter a batch tool you run
  a few times a day, not a daemon, which is why the primary route
  moved off OpenRouter, first to Gemini and then to Groq; each free
  tier limits differently (daily count, per-key rate, tokens per
  minute), and the SDK's burst pattern is what has to fit
  (FINDINGS.md F8, F15 and F17).
  The relay logs every request so the budget is auditable either way.

## Files

- `run.py` — entrypoint and CLI.
- `repositter/triage.py` — the four-stage orchestrator.
- `repositter/tools.py` — custom tools (`fetch_open_items`,
  `propose_github_write`).
- `repositter/github_api.py` — small GitHub REST client.
- `repositter/relay.py` — loopback provider relay (credential seam;
  Groq, Gemini and OpenRouter wired).
- `repositter/portal.py` — Cortensor Portal Gemma classify route
  (environment key only, max_tokens floor 512, subagent fallback).
- `scripts/live_judge_demo.py` — live fetch, live Portal health,
  Portal classify and fallback contract in one command.
- `repositter/schemas.py` — `TriageReport` / `ScanReport` models.
- `JUDGE.md` — three minute offline evidence and own key run path.
- `scripts/judge_setup.py` — one command config, skill admission, doctor.
- `scripts/verify_evidence.py` — offline headline claim verifier.
- `scripts/portal_probe.py` — unauthenticated Cortensor Portal and
  gemma4 capacity probe plus the sanitized authenticated follow up
  record (F21); the script itself never sends or stores a credential.
- `skills/triage-rubric/SKILL.md` — the triage rubric skill.
- `FINDINGS.md` — building blocks tested and every friction point or
  bug found, with reproductions. `DEMO.md` — the demo recording
  runbook.

Hosted live judge path is live at
https://repositter-classify.onrender.com and the Pages dashboard
https://godson-droid.github.io/repositter/ defaults to it with no query
parameter: health, Classify live, Run quorum live, maintainer chat and
the closed loop moat flow are live first, recorded replay is the labelled
fallback. Portal Gemma is primary and Gemini is the configured fallback,
with keys held only in the Render environment; Groq is not configured on
the hosted service. Live smoke on 2026-12-18: health 200 live with
portal-gemma and gemini present; dashboard classify 200 in 9.965s (dated 2026-12-18 smoke call; later live calls differ, for example 15.933s quorum and 5.68s classify on 2026-12-19, each labelled by its own call).
Portal Gemma started first, Gemini hedged in after 5s and won with
bug, and the pending Portal attempt was recorded hedged out, not as
Portal success or dissent. Quorum, chat and closed loop routes also
returned 200 live in hosted smoke, with fallback attribution preserved
where Gemini carried the verdict. Proof state: 634 collected tests,
offline evidence verifier 28/28, live probes 108/108, CI green
on main. Deploy pack: docs/HOSTED_JUDGE_PATH.md. Local route
remains `python3 scripts/classify_server.py --port 8765`.
Another upstream issue was filed:
[openminion issue 1230](https://github.com/openminion/openminion/issues/1230),
tool names leaking into submit_output only internal calls on Groq.
Maintainer review narrowed the attribution: the schema errors match
two different structured shapes, not one Decision request, and that
narrowing is accepted on the issue with redacted relay evidence, no
reconstruction and no paid rerun. Finding F2 was filed upstream as
[openminion issue 1275](https://github.com/openminion/openminion/issues/1275)
on 2026-12-18 after duplicate search; related issue 329 is closed and
issue 1159 is distinct. Maintainer review then narrowed F2, and the
broad list invisibility claim is withdrawn: a repository qualified
`skill list` exposes the pending skill on 0.1.27. The remaining narrow
gap is the default list and versionless show, validate and debug lookup
returning no skills or `NOT_FOUND` without pointing to the repository
qualified view or the admission step. Evidence:
https://github.com/openminion/openminion/issues/1275#issuecomment-7831659403
No maintainer confirmation of the remaining gap is claimed. Issues 1280 and 1281 were also filed upstream on 2026-12-18: https://github.com/openminion/openminion/issues/1280 covers memory key canonicalization guidance, and https://github.com/openminion/openminion/issues/1281 covers telemetry response shape and internal call stats. No maintainer confirmation is claimed for either.


## Labelled benchmark and live endpoint

Which number means what, stated before the detail: the
81.1 percent v4 result is on the frozen expanded 90 and is
exploratory after its amendment, not a fresh holdout.
Fresh holdouts are weaker and published beside it: v4
48.5 percent (16 of 33), v5 53.3 percent (40 of 75) with
question recall 9.5 percent, v6 blocked first then completed
33 of 56 with 23 errors counted wrong, infrastructure blocked negative, v7 deterministic 50.0 percent (27 of 54) with an
exploratory docs guard, and v8 fresh guard confirmation
neutral across 103 rows in 16 fresh repositories because
the guard never fired, so the guard remains unconfirmed.
Full table and proofs: docs/BENCHMARK.md.

90 closed issues from four public repositories, maintainer label as ground
truth, labels stripped before classification, frozen before the run and
containing the original 36 as a scored subset. V1 calibrated rubric
ensemble reached 68.9 percent against a 52.2 percent keyword baseline.
A preregistered v2 capability remedy rubric, fixed before its run in
docs/BENCHMARK_V2_PREREGISTRATION.md, reached 70.0 percent (63 of 90)
expanded and 69.4 percent on the frozen 36, same model, every row
counted. Feature recall rose 40.0 to 45.0 percent and remains the weak
spot; docs recall 56.7 percent. V3 boundary adjudication was preregistered and published as a negative result at 68.9 percent with feature recall unchanged at 45.0 percent, so v2 stays default; secondary category capture records the docs enhancement boundary for maintainer approval, and quorum deadline mode bounds Portal latency. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent, docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands. V6 symptom stated maintainer question, preregistered before any v6 fetch, learned larger disjoint symptom taxonomy profiles from 2000 recent closed issues per repository and ran a fresh holdout of 56 issues in new repositories. Profiles showed symptom stated history is bug dominated, four promotions fired, one helped and three hurt, and free tier caps across Gemini, Groq and OpenRouter left the later completion pass at 33 of 56 rows completed with 23 errors counted wrong, accuracy 35.7 percent and question recall 8.3 percent on that proof. V6 is an infrastructure blocked negative result, question recall 9.5 percent from v5 is not fixed, docs 61.5 percent and latency improvement from v5 stand, prior default stands, rerun resumes error rows only. V7 repo label semantics preregistered: fresh holdout 54, question recall 43.3 percent, secondary question recall 73.3 percent, docs guard exploratory accuracy 50.0 percent, maintainer correction learning on approval. V8 fresh confirmation of that guard, preregistered before fetch, ran 66 plus 37 rows in 16 entirely fresh repositories disjoint from every prior scored and profile set: base, unguarded and guarded identical at 42.4 percent (28 of 66) and 40.5 percent (15 of 37), zero promotions fired and zero blocked in either attempt, so the guard is neutral on fresh data and remains unconfirmed, published in docs/BENCHMARK.md with both proofs. Modelled cost $0.2588 per 1000 issues. Multi repo scan and
the live classify endpoint are documented in docs/BENCHMARK.md, with the
maintainer workflow comparison in docs/MAINTAINER_WORKFLOW.md.

## Multi router quorum and maintainer chat

Quorum classify votes Portal Gemma, Gemini and Groq independently and
concurrently under a 90 second ceiling with a 15 second quorum grace
after the first answered vote (pending votes past grace are recorded
grace exceeded, not success or dissent), preserves dissent and router
failures, and reports per router latency. Maintainer chat answers grounded questions and can
classify a pasted issue through the quorum, compare and reference
verdicts across turns, record maintainer corrections and notes, and
recall them; it can never execute a GitHub write. Recorded run: four items, three unanimous, one Gemini
HTTP 503 absorbed. See docs/QUORUM_CHAT.md and
runs/quorum-chat/proof.json. Endpoints: POST /quorum and POST /chat
beside POST /classify.

## Closed loop moat

One command runs every mechanism as a single loop, each stage output
feeding the next: recorded repo label semantics profile (ruff, n 142)
to Portal, Gemini and Groq quorum with dissent preserved and a
deadline exhibit, to a held secondary taxonomy proposal, to a
maintainer correction in chat that updates the profile (question rate
0.2308 to 0.2593, three consistent corrections flip promotion), to an
approval gated write hold (two blocked attempts, one mock write,
second approval blocked, zero real writes inside that loop artifact;
separately, one approved real write landed 19 Dec 2026, see
[docs/REAL_WRITE_LANDED.md](docs/REAL_WRITE_LANDED.md)), to benchmark negatives v3, v5, v6 and v8
published beside the wins, to multi repo probes where the same item
promotes under one of eight recorded profiles, with every stage hash
chained for offline recomputation. Without provider keys the Portal
leg is the recorded Portal Gemma vote and the dissent and deadline
exhibits are injected, each labelled in the artifact. Run
`.venv/bin/python scripts/moat_proof.py`; artifact
`runs/moat-closed-loop/proof.json`; rival gap per stage, dashboard
copy and video script in docs/MOAT_CLOSED_LOOP.md.

Testnet anchor: closed loop evidence chain head anchored on Nervos CKB testnet, tx 0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, explorer https://testnet.explorer.nervos.org/transaction/0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, details docs/TESTNET_ANCHOR.md. Testnet only, not mainnet, not Aevum.
