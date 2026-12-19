# Buidl submission package: RepoSitter (Cortensor Hackathon #5)

Updated 2026-12-18. This file mirrors the current submission state.
Nothing in this update has been published by this edit.

## Package notes (not for the editor)

- BUIDL 51339: https://dorahacks.io/build/51339
- Repo: https://github.com/Godson-droid/repositter
- Dashboard: https://godson-droid.github.io/repositter/
- Current demo video: https://youtu.be/sZb9w1C5e04 (1 minute 41 seconds, captioned, published 2026-12-19)
  
- Community projects PR: https://github.com/CryptoNodeID/cortensor-community-projects/pull/2 (replacement for the original PR 224, which disappeared after the repository move)
  (open, awaiting code owner review at last check)
- SDK pinned `openminion==0.1.27`; 646 tests passing; 22 numbered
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
- Issue 805 filed upstream; fix PR 815 merged. Second upstream issue 1230 filed 2026-12-17. Finding F2 filed as issue 1275 on 2026-12-18; maintainer review narrowed it and the broad list invisibility claim is withdrawn, because a repository qualified `skill list` exposes the pending skill on 0.1.27. The remaining gap is the default list and versionless lookup returning no skills or NOT_FOUND without pointing to that view or the admission step. No maintainer confirmation of the remaining gap is claimed. F16 silent no op success was filed as issue 1304 on 2026-12-19; findings are 1 confirmed merged, 5 filed upstream, 14 self reported, 2 historical.
- Benchmark upgraded 2026-12-17: 90 labelled closed issues frozen before the run. V1 ensemble 68.9 percent; preregistered v2 capability remedy ensemble 70.0 percent (63 of 90) against 52.2 percent keyword baseline, frozen 36 subset 69.4 percent, feature recall rose 40.0 to 45.0 percent and remains the weak spot. See docs/BENCHMARK.md and docs/BENCHMARK_V2_PREREGISTRATION.md.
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

Current state. Pinned to OpenMinion SDK 0.1.27, with 646 tests passing and 22 numbered findings. On SDK 0.1.27 the live scan fetched 25 open items, classify returned a typed report for pull request 1202, record landed after a caught silent refusal and retry, propose held at the confirmation gate with zero writes, and approved resume executed exactly one mock write with zero real GitHub writes. I also signed in to Cortensor Portal, created a Portal issued key, and tested Gemma. Low token budgets returned empty reasoning. Raising the budget fixed it: at max_tokens 512 Gemma returned usable bug JSON ({"label":"bug","confidence":0.95,"reason":"crash"}, chatcmpl-264) and at max_tokens 1024 it returned usable docs JSON (chatcmpl-607), while max_tokens 128 stayed empty with finish_reason length (chatcmpl-43). Usable Gemma classification is proven in the Portal playground. The pipeline now classifies through Portal Gemma when CORTENSOR_API_KEY is set in the environment (max_tokens floored at 512, one retry at 1024 on empty reasoning), with the delegated subagent as fallback on any Portal failure; without a key the subagent route runs as before. The key is never stored in this repo, the proof, or the bundle. Earlier 429 and 503 capacity responses remain part of finding F21. That result is finding 21, the pipeline Portal route is finding 22, with the key kept out of the repo and proof.

Multi router quorum and maintainer chat. Quorum classify votes Portal Gemma, Gemini and Groq independently and concurrently, preserves dissent and router failures, and reports per router latency; agreement is stated unanimous, majority, tie broken or single, with tie precedence Portal then Gemini then Groq. Maintainer chat answers grounded questions and can classify a pasted issue through the quorum; it can never approve or execute a GitHub write. Recorded run: four items, three unanimous, one Gemini HTTP 503 absorbed, no Portal key in that run stated plainly. See docs/QUORUM_CHAT.md and runs/quorum-chat/proof.json. Endpoints: POST /quorum and POST /chat beside POST /classify.

Benchmark: 90 labelled closed issues frozen before the run, maintainer label as ground truth with labels stripped before classification, containing the original 36 as a scored subset. V1 calibrated rubric ensemble reached 68.9 percent (62 of 90). A preregistered v2 capability remedy rubric reached 70.0 percent (63 of 90) against a 52.2 percent keyword baseline expanded, and 69.4 percent on the frozen 36, same model, every row counted. Feature recall rose 40.0 to 45.0 percent and remains the weak spot; docs recall 56.7 percent. V3 boundary adjudication was preregistered and published as a negative result at 68.9 percent with feature recall unchanged at 45.0 percent, so v2 stays default; secondary category capture records the docs enhancement boundary for maintainer approval, and quorum deadline mode bounds Portal latency. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent, docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands. V6 symptom stated maintainer question, preregistered before any v6 fetch, learned larger disjoint symptom taxonomy profiles from 2000 recent closed issues per repository and ran a fresh holdout of 56 issues in new repositories. Profiles showed symptom stated history is bug dominated, four promotions fired, one helped and three hurt, and free tier caps across Gemini, Groq and OpenRouter left the later completion pass at 33 of 56 rows completed with 23 errors counted wrong, accuracy 35.7 percent and question recall 8.3 percent on that proof. V6 is an infrastructure blocked negative result, question recall 9.5 percent from v5 is not fixed, docs 61.5 percent and latency improvement from v5 stand, prior default stands, rerun resumes error rows only. V7 repo label semantics preregistered: fresh holdout 54, question recall 43.3 percent, secondary question recall 73.3 percent, docs guard exploratory accuracy 50.0 percent, maintainer correction learning on approval. See docs/BENCHMARK.md.

Links
Repo: https://github.com/Godson-droid/repositter
Dashboard: https://godson-droid.github.io/repositter/
Demo video: https://youtu.be/sZb9w1C5e04
Community projects pull request: https://github.com/CryptoNodeID/cortensor-community-projects/pull/2 (replacement for the original PR 224, which disappeared after the repository move)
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
6. A pending project skill is missing from the default skill list and versionless lookup returns NOT_FOUND, with no pointer to the repository qualified list or the admission step. Maintainer review narrowed this finding on issue 1275 and the broader invisibility claim is withdrawn.
7. Tool names in agent instructions can leak into SDK internal decision calls and make the provider reject the request, so scan is deterministic by default and agent scan is opt in.
8. Gemma reasoning starves low token budgets. At max_tokens 512 and 1024 it returned usable typed JSON, while 128 stayed empty, and earlier attempts hit 429 and 503 capacity limits.

What I learned
I learned that an agent real cost is the runtime hidden calls, not the tool calls I can see, so I log every model request. I learned that a success signal means nothing without a read back. And I learned that useful SDK feedback comes from building something real and writing down every surprise with a reproduction.

V8 fresh guard confirmation neutral across 103 rows in 16 fresh repositories, guard never fired and remained unconfirmed at that time. V13 guard confirmation, preregistered before fetch, ran 160 fresh rows across 16 repositories with no organisation overlap: current v10 with the question intent guard scored 89 of 160 (55.6 percent) against legacy guard off 86 of 160, prior default 83 of 160 and keyword 82 of 160. Question hits held at 11 of 20 while question false positives fell from 22 to 17, paired discordant 3 to 0, so the preregistered decision rule confirms the guard. Absolute accuracy stays modest and feature recall is 41.8 percent, stated plainly.

Review deductions, closed and unclosable: docs/REVIEW_DEDUCTIONS_CLOSURE.md

Testnet anchor: closed loop evidence chain head anchored on Nervos CKB testnet, tx 0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, explorer https://testnet.explorer.nervos.org/transaction/0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, details docs/TESTNET_ANCHOR.md. Testnet only, not mainnet, not Aevum.

Update 19 Dec 2026: one approved real GitHub write landed on SDK 0.1.27, bug label on Godson-droid/repositter-scratch issue 1 after the exact approval at the policy hold, labeled event 39928911846 at 2026-12-19T05:52:13Z, labels before empty and after bug. Proof: docs/REAL_WRITE_LANDED.md and runs/run-0127-real-write-proof/landed.json.

Presentation sync 2026-12-19: quorum grace 15 seconds after first answered vote inside 90 second ceiling. Classify times are dated separate calls: 9.965s smoke 2026-12-18, 5.68s classify and 15.933s quorum 2026-12-19. Proposed pricing untested, zero external users: $9 per repository per month, $29 team. One approved real write landed in the current 19 Dec proof, separate from the historical November scratch label proof. Hosted Portal completion not claimed; Gemini carried dated hosted attempts and Portal capacity failures are preserved.
