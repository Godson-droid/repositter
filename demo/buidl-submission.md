# Buidl submission package: RepoSitter (Cortensor Hackathon #5)

Updated 2026-12-17. This file mirrors the current submission state.
Nothing in this update has been published by this edit.

## Package notes (not for the editor)

- BUIDL 51339: https://dorahacks.io/build/51339
- Repo: https://github.com/Godson-droid/repositter
- Dashboard: https://godson-droid.github.io/repositter/
- Current demo video: https://youtu.be/6Ao9e7vKWUw (2 minutes
  24 seconds, captioned, published 2026-12-17)
- Community projects PR: https://github.com/cortensor/community-projects/pull/224
  (open, awaiting code owner review at last check)
- SDK pinned `openminion==0.1.27`; 87 tests passing; 22 numbered
  findings, F1 to F22.
- Proof on SDK 0.1.27: live deterministic scan fetched 25 open items;
  live classify returned a typed TriageReport for PR #1202; record
  stage landed after a caught silent refusal retry and store read
  back; propose held at the policy confirmation gate with zero writes;
  approved resume executed exactly one mock write with zero real
  GitHub writes (`runs/run-0127-propose-resume-proof/`).
- Portal and Gemma (F21): operator signed in and created a Portal
  issued key. Low token budgets returned empty reasoning. Raising the budget fixed it: at max_tokens 512 Gemma returned usable bug JSON ({"label":"bug","confidence":0.95,"reason":"crash"}, chatcmpl-264) and at max_tokens 1024 it returned usable docs JSON (chatcmpl-607), while max_tokens 128 stayed empty with finish_reason length (chatcmpl-43). Usable Gemma classification is proven in the Portal playground. The pipeline now classifies through Portal Gemma when CORTENSOR_API_KEY is set in the environment (max_tokens floored at 512, one retry at 1024 on empty reasoning), with the delegated subagent as fallback on any Portal failure; without a key the subagent route runs as before. The key is never stored in this repo, the proof, or the bundle. Earlier 429 and 503 capacity responses remain part of finding F21. No key is stored in the repo, proof, or
  bundle.
- Issue 805 filed upstream; fix PR 815 merged. Second upstream issue 1230 filed 2026-12-17.
- Benchmark upgraded 2026-12-17: 90 labelled closed issues frozen before the run. V1 ensemble 70.0 percent; preregistered v2 capability remedy ensemble 70.0 percent (63 of 90) against 52.2 percent keyword baseline, frozen 36 subset 69.4 percent, feature recall rose 40.0 to 45.0 percent and remains the weak spot. See docs/BENCHMARK.md and docs/BENCHMARK_V2_PREREGISTRATION.md.
- Quorum and chat: Multi router quorum and maintainer chat. Quorum classify votes Portal Gemma, Gemini and Groq independently and concurrently, preserves dissent and router failures, and reports per router latency; agreement is stated unanimous, majority, tie broken or single, with tie precedence Portal then Gemini then Groq. Maintainer chat answers grounded questions and can classify a pasted issue through the quorum; it can never approve or execute a GitHub write. Recorded run: four items, three unanimous, one Gemini HTTP 503 absorbed, no Portal key in that run stated plainly. See docs/QUORUM_CHAT.md and runs/quorum-chat/proof.json. Endpoints: POST /quorum and POST /chat beside POST /classify.
- Deadline: 19 December 2026 08:59 WAT.

## Editor text

Project name
RepoSitter

Tagline
The triage agent that remembers.

Description
I built RepoSitter because maintainers drown in untriaged issues. It watches a GitHub repo, reads the open issues and pull requests, skips the ones it already triaged in earlier runs, classifies the new ones, records each verdict in persistent memory, and never writes to GitHub without a human saying yes.

RepoSitter runs in four stages. First it scans and checks persistent memory for anything already triaged. Then a bounded classifier subagent returns a typed report with category, priority, a short summary, suggested labels, and a suggested next action. Then it records each verdict in memory and reads the store back, because a run can report success while doing nothing. Finally it proposes one label write through a dangerous tool, so the policy engine pauses the run until a human approves on the same thread. No approval, no write.

Current state. Pinned to OpenMinion SDK 0.1.27, with 87 tests passing and 22 numbered findings. On SDK 0.1.27 the live scan fetched 25 open items, classify returned a typed report for pull request 1202, record landed after a caught silent refusal and retry, propose held at the confirmation gate with zero writes, and approved resume executed exactly one mock write with zero real GitHub writes. I also signed in to Cortensor Portal, created a Portal issued key, and tested Gemma. Low token budgets returned empty reasoning. Raising the budget fixed it: at max_tokens 512 Gemma returned usable bug JSON ({"label":"bug","confidence":0.95,"reason":"crash"}, chatcmpl-264) and at max_tokens 1024 it returned usable docs JSON (chatcmpl-607), while max_tokens 128 stayed empty with finish_reason length (chatcmpl-43). Usable Gemma classification is proven in the Portal playground. The pipeline now classifies through Portal Gemma when CORTENSOR_API_KEY is set in the environment (max_tokens floored at 512, one retry at 1024 on empty reasoning), with the delegated subagent as fallback on any Portal failure; without a key the subagent route runs as before. The key is never stored in this repo, the proof, or the bundle. Earlier 429 and 503 capacity responses remain part of finding F21. That result is finding 21, the pipeline Portal route is finding 22, with the key kept out of the repo and proof.

Multi router quorum and maintainer chat. Quorum classify votes Portal Gemma, Gemini and Groq independently and concurrently, preserves dissent and router failures, and reports per router latency; agreement is stated unanimous, majority, tie broken or single, with tie precedence Portal then Gemini then Groq. Maintainer chat answers grounded questions and can classify a pasted issue through the quorum; it can never approve or execute a GitHub write. Recorded run: four items, three unanimous, one Gemini HTTP 503 absorbed, no Portal key in that run stated plainly. See docs/QUORUM_CHAT.md and runs/quorum-chat/proof.json. Endpoints: POST /quorum and POST /chat beside POST /classify.

Benchmark: 90 labelled closed issues frozen before the run, maintainer label as ground truth with labels stripped before classification, containing the original 36 as a scored subset. V1 calibrated rubric ensemble reached 70.0 percent (62 of 90). A preregistered v2 capability remedy rubric reached 70.0 percent (63 of 90) against a 52.2 percent keyword baseline expanded, and 69.4 percent on the frozen 36, same model, every row counted. Feature recall rose 40.0 to 45.0 percent and remains the weak spot; docs recall 56.7 percent. See docs/BENCHMARK.md.

Links
Repo: https://github.com/Godson-droid/repositter
Dashboard: https://godson-droid.github.io/repositter/
Demo video: https://youtu.be/6Ao9e7vKWUw
Community projects pull request: https://github.com/cortensor/community-projects/pull/224
Bug report filed from this build: https://github.com/openminion/openminion/issues/805
Fix pull request merged: https://github.com/openminion/openminion/pull/815
Second upstream issue: https://github.com/openminion/openminion/issues/1230
Judge path: https://github.com/Godson-droid/repositter/blob/main/JUDGE.md
Benchmark: https://github.com/Godson-droid/repositter/blob/main/docs/BENCHMARK.md
Quorum and chat: https://github.com/Godson-droid/repositter/blob/main/docs/QUORUM_CHAT.md

Building blocks I tested
1. Agent execution with typed outputs, fresh sessions, run ids, and telemetry.
2. A real hosted model on the free tier through a loopback relay that logs every request.
3. Custom tools, including a read only fetch tool and a dangerous write tool gated by policy.
4. Built in skill tools with a rubric skill ingested and admitted before use.
5. Persistent memory with one fact record per triaged item, read back by later runs.
6. Bounded subagent delegation returning a validated typed report.
7. Sessions, with cross run state in memory rather than session context.
8. Permissions and policy, with memory writes auto approved by rule and GitHub writes held for human approval and resumed only after approval.
9. Diagnostics, including doctor checks, run ids, telemetry, and the relay request log.
10. Cortensor Portal gateway health, key gated model access, and authenticated Gemma attempts.

Headline findings
1. One run costs far more model requests than its visible tool calls, which changes free tier budgeting.
2. A run can return success while doing nothing, so every stage is judged by tool calls or read back.
3. Free tier limits differ by provider, and relay side pacing sized from limit headers makes the Groq route survivable.
4. The memory operator CLI could not run in the standard layout. I filed issue 805 and fix pull request 815 merged.
5. Typed outputs are fragile with small free models, so the orchestrator salvages JSON from prose and owns identity fields.
6. An ingested skill is invisible until admitted, and nothing says so.
7. Tool names in agent instructions can leak into SDK internal decision calls and make the provider reject the request, so scan is deterministic by default and agent scan is opt in.
8. Gemma reasoning starves low token budgets. At max_tokens 512 and 1024 it returned usable typed JSON, while 128 stayed empty, and earlier attempts hit 429 and 503 capacity limits.

What I learned
I learned that an agent real cost is the runtime hidden calls, not the tool calls I can see, so I log every model request. I learned that a success signal means nothing without a read back. And I learned that useful SDK feedback comes from building something real and writing down every surprise with a reproduction.

## Gap closure update (2026-12-17)

- 87 tests; benchmark 70.0% on the 90-issue benchmark (feature recall 45%); evidence verifier 18 checks.
- Chat depth: compare view and correction notes added to the quorum chat flow (see `docs/QUORUM_CHAT.md`).
- Portal quorum Route A (Cortensor Portal playground, model `gemma4`, `max_tokens` 512, key `RepoSitterQuorum` created for this run and revoked immediately after; secret never published):

| Item | Portal label | Confidence | HTTP | Completion | Latency | Tokens |
|---|---|---:|---:|---|---:|---:|
| Crash on startup with traceback | bug | 0.98 | 200 | chatcmpl-572 | 47341 ms | 502 |
| Docs: how to enable polling | docs | 0.98 | 200 | chatcmpl-500 | 64292 ms | 455 |
| Add support for webhook retries | feature | 0.98 | 200 | chatcmpl-387 | 37674 ms | 423 |
| Polling is confusing and incompatible | question | 0.90 | 200 | chatcmpl-291 | 17050 ms | 128 |

With the Portal vote included, crash/docs/webhook are unanimous across Gemini, Groq and Portal. The ambiguous polling item splits question (Gemini + Portal) vs feature (Groq), so the quorum still misses the expected bug label there; that correction note is recorded honestly and such split items stay held for a human.
- Dashboard: https://godson-droid.github.io/repositter/ - Demo video (current, public): https://youtu.be/6Ao9e7vKWUw - DoraHacks BUIDL: https://dorahacks.io/build/51339 - Community-projects PR: https://github.com/cortensor/community-projects/pull/224
- Video: Voice3 rebuild upload is pending (no mp4 was granted in this publishing run, and the old video was not re-uploaded); the current public video link above remains the published demo until the rebuild is uploaded and links are swapped.
