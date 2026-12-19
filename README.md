# RepoSitter

**For Cortensor builders:** RepoSitter is a maintainer triage agent built on the OpenMinion 0.1.27 Python SDK and Cortensor Portal Gemma. It turns an open GitHub queue into typed, remembered triage reports, preserves provider dissent, and holds every GitHub write behind explicit human approval with read back verification.

[Hosted demo](https://repositter-classify.onrender.com) · [Dashboard](https://godson-droid.github.io/repositter/) · [Demo video](https://youtu.be/sZb9w1C5e04) · [Judge guide](JUDGE.md) · [Findings](FINDINGS.md)

## Judge decision evidence

| Question | Evidence | Honest limit |
| --- | --- | --- |
| Does it work end to end? | Scan, classify, record, approval hold and approved resume are implemented and artifact backed. In the current 19 Dec 2026 proof, one approved real write landed: the `bug` label on [scratch issue 1](https://github.com/Godson-droid/repositter-scratch/issues/1), event `39928911846`. See [docs/REAL_WRITE_LANDED.md](docs/REAL_WRITE_LANDED.md). A separate historical November proof applied the `documentation` label to scratch issue 3. | The real write target was the author scratch repository, not a third party queue. |
| Is OpenMinion used meaningfully? | Typed agent outputs, admitted rubric skill, custom tools, persistent memory, bounded subagents, sessions, policy confirmation, thread resume and diagnostics are exercised in the pipeline. | Deterministic scan is the default because agent instruction tool names leaked into structured calls on one provider route. The agent scan remains available and the failure is documented. |
| Is Portal Gemma real? | Portal Gemma is configured first server side when `CORTENSOR_API_KEY` is set, with Gemini as the hosted hedge fallback. Groq is not hosted and OpenRouter code is not configured on the hosted service. Usable JSON was measured at `max_tokens` 512 and 1024; 128 returned empty reasoning. The hosted path records every attempt and never relabels a fallback win as Portal success. | **A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false. Completion mode uses max_tokens 768, an 80 second hedge and an 88 second provider timeout.** Earlier dated hosted classify calls on 18 and 19 Dec 2026 were carried by Gemini after Portal was hedged out or capacity failed. See [docs/PORTAL_COMPLETION_LANDED.md](docs/PORTAL_COMPLETION_LANDED.md). |
| What did building block testing find? | 22 numbered findings. **F9 is the maintainer confirmed finding through merged fix PR 815; 5 filed upstream including F16 as issue 1304, 14 self reported with local artifacts, 2 historical. F1 duplicates existing issue 1157 and is not confirmed.** See the [confirmation matrix](docs/FINDINGS_CONFIRMATION_MATRIX.md). | Confirmation depth is the main gap against the strongest rival builds. Filed and self reported findings are not presented as confirmed. |
| Can a judge reproduce it? | 653 collected tests passing from 372 test functions, offline evidence verifier 28/28, live probes 108/108, one command offline verification and a one command own key setup in [JUDGE.md](JUDGE.md). | Live provider behaviour still depends on provider capacity and the judge key. |
| Is classification quality proven? | A labelled benchmark publishes frozen set results, fresh holdouts, keyword baselines and negative versions beside the wins in [docs/BENCHMARK.md](docs/BENCHMARK.md). | Fresh holdout generalisation and question recall remain weak. The strongest frozen result is not a fresh holdout result. |
| Is there market proof? | One external user run on 19 Dec 2026: Pax ran the hosted demo with no sign in and no writes, five openminion issues classified plus quorum and closed loop calls. See [docs/EXTERNAL_USER_RUN_2026_12_19.md](docs/EXTERNAL_USER_RUN_2026_12_19.md) and [docs/MARKET_AND_PRICING.md](docs/MARKET_AND_PRICING.md). | **One external user run, not a maintainer pilot scorecard. Pricing is untested. No revenue is claimed. Alex Chernysh is not counted as a user.** |

![RepoSitter proof at a glance](https://raw.githubusercontent.com/Godson-droid/repositter/main/docs/assets/proof-at-a-glance.png)

## Why this matters to Cortensor builders

RepoSitter is a reusable pattern for agents that must act on a real queue without becoming unsafe automation:

1. **Memory before model spend.** Persistent OpenMinion memory records completed triage, so repeat runs skip known items instead of paying to classify the same queue again.
2. **Portal first, attribution always.** Portal Gemma starts first. Gemini can hedge in for latency, but the attempt ledger says which provider actually answered, which was hedged out, and which failed.
3. **Dissent is evidence.** Quorum votes preserve disagreement and provider failures instead of collapsing them into a false consensus.
4. **Writes require a human decision.** A dangerous GitHub write pauses in the SDK policy flow. Approval resumes the same thread, executes once, then reads the result back.
5. **Failure becomes a finding.** Silent no op success, typed output fragility, memory key rewriting, skill admission visibility, telemetry gaps and Portal capacity shapes are reproduced, bounded and separated by confirmation status.

Reusable parts: Portal classify adapter, hedged provider ledger, quorum deadline logic, approval gated writes, evidence verifier, benchmark harness and findings matrix. See [docs/BUILDER_WORKFLOW_AND_PILOT.md](docs/BUILDER_WORKFLOW_AND_PILOT.md).

Findings detail: F9 is confirmed through merged fix PR 815. Filed upstream mapping: invented tool mechanism component of compound F19 [issue 1230](https://github.com/openminion/openminion/issues/1230), F2 [issue 1275](https://github.com/openminion/openminion/issues/1275), F7 [issue 1280](https://github.com/openminion/openminion/issues/1280), F4 and F8 [issue 1281](https://github.com/openminion/openminion/issues/1281), and F16 silent no op success [issue 1304](https://github.com/openminion/openminion/issues/1304) only. Maintainer narrowing was accepted on 1230 and 1275 without claiming confirmation of the remaining gaps. Findings arithmetic: 1 confirmed (F9) + 5 filed findings (F2, F4, F7, F8 and F16) + 14 self reported (including compound F19) + 2 historical = 22. The five filed findings sit across four issues because F4 and F8 share issue 1281; a fifth filed issue, 1230, covers only the invented tool mechanism component of compound F19, so five filed issues touch six finding labels without double counting F19. For F2, the broad list invisibility claim is withdrawn; the narrow default lookup gap remains at https://github.com/openminion/openminion/issues/1275#issuecomment-7831659403.

## Run it

Verify the evidence offline:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/verify_all.py
```

Run one read only triage item with your own Groq key:

```bash
export GROQ_API_KEY=your_key_here
.venv/bin/python scripts/judge_setup.py --provider groq
.venv/bin/python run.py --run-name judge-01 --max-items 1 --no-propose
```

`--no-propose` keeps the first run read only on GitHub. Public target repositories need no GitHub credential for reads. Portal Gemma is used when `CORTENSOR_API_KEY` is set in the environment; keys are never stored in this repository or exposed to the browser.

## How a run works

1. **Scan.** Fetch open issues and pull requests, read persistent memory, and separate new items from items already triaged.
2. **Classify.** Send each new item to Portal Gemma first when configured, with a bounded subagent fallback. Return a typed `TriageReport` with category, priority, summary, suggested labels and next action. Identity fields are restamped from the fetch and labels are filtered to the rubric vocabulary.
3. **Record.** Write one memory record per report and verify it by store read back. A success response with zero tool calls is treated as failure, not proof.
4. **Propose.** Ask the policy engine to hold a suggested GitHub label write. Nothing is written without approval. Approved execution is verified by API read back.

Every run writes inspectable artifacts under `runs/<run-name>/`, including scan data, typed reports, record verification and approval state.

## Hosted judge path

The hosted service exposes health, classify, quorum, maintainer chat and the closed loop flow. Portal Gemma is configured first server side and Gemini is the configured hosted fallback. Groq is not hosted and OpenRouter code is not configured on the hosted service. Classify uses a 5 second hedge for judge latency and a 90 second ceiling. Quorum uses a 90 second ceiling with a 15 second grace after the first answered vote. Pending attempts are recorded as hedged out or grace exceeded, never as success or dissent.

Earlier dated calls were Gemini carried. Then a genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, 71.753 seconds, completion chatcmpl-889, Gemini not started, fallback false. Completion mode uses max_tokens 768, an 80 second hedge and an 88 second provider timeout. See [docs/PORTAL_COMPLETION_LANDED.md](docs/PORTAL_COMPLETION_LANDED.md).

Relay: 624 completions averaging 17.96 seconds, 15 Nov to 18 Dec 2026 UTC.

## Findings at their real strength

- **Confirmed and merged:** F9, memctl failing without `memory.yaml`, issue 805 and fix PR 815 merged on 27 Nov 2026.
- **Filed upstream, not maintainer confirmed:** invented tool mechanism component of compound F19 issue 1230 on tool names leaking into structured calls, F2 issue 1275 on pending skill visibility, F7 issue 1280 on memory key canonicalization guidance, F4 and F8 issue 1281 on telemetry response shape and internal call stats, and F16 issue 1304 only, on silent no op success.
- **Self reported:** 14 findings with local reproductions, artifacts or provider evidence, including compound F19; only its invented tool mechanism component is filed as issue 1230.
- **Historical:** 2 dated findings kept as chronology.

Full audit and proposals: [FINDINGS.md](FINDINGS.md) and [confirmation matrix](docs/FINDINGS_CONFIRMATION_MATRIX.md).

## Benchmark negatives stay visible

The benchmark separates frozen set evidence from fresh holdout evidence. V2 reached 70.0 percent on the frozen expanded 90. V4 taxonomy reached 81.1 percent on that frozen set after amendment, while its fresh holdout was 48.5 percent. Later fresh holdouts exposed weak question recall and several negative versions. Those results remain published because a maintainer needs the failure shape, not only the best number.

The closure sprint preregistered v12 before fetching eight fresh repositories. Yield was only 21 rows, deterministic signal accuracy was 38.1 percent against 42.9 percent keyword, primary question recall was 0.0 percent and secondary capture was 66.7 percent. V12 is published as a negative result in [docs/BENCHMARK.md](docs/BENCHMARK.md); it does not test the model ensemble or Portal route.

V13 guard confirmation, preregistered before fetch, ran 160 fresh rows across 16 repositories with no organisation overlap: current v10 with the question intent guard scored 89 of 160 (55.6 percent) against legacy guard off 86 of 160, prior default 83 of 160 and keyword 82 of 160. Question hits held at 11 of 20 while question false positives fell from 22 to 17, paired discordant 3 to 0, so the preregistered decision rule confirms the guard. Absolute accuracy stays modest and feature recall is 41.8 percent, stated plainly. Full proof in [docs/BENCHMARK.md](docs/BENCHMARK.md).

## Closed loop

One flow joins repository label semantics, Portal and fallback quorum, secondary taxonomy, maintainer correction learning, approval gated writing, benchmark negatives, multi repository probes and hash chained evidence. The recorded loop artifact contains zero real writes inside that artifact; the separate current 19 Dec approved real write is documented above, distinct from the historical November scratch label proof. Run `.venv/bin/python scripts/moat_proof.py` or read [docs/MOAT_CLOSED_LOOP.md](docs/MOAT_CLOSED_LOOP.md).

![The closed loop](docs/assets/closed-loop.png)

## Evidence index

- [JUDGE.md](JUDGE.md): three minute offline verification and own key run.
- [DEMO.md](DEMO.md): demo runbook and final video.
- [FINDINGS.md](FINDINGS.md): all 22 findings with reproductions.
- [docs/FINDINGS_CONFIRMATION_MATRIX.md](docs/FINDINGS_CONFIRMATION_MATRIX.md): confirmed, filed, self reported and historical separation.
- [docs/BENCHMARK.md](docs/BENCHMARK.md): labelled benchmark, fresh holdouts and negatives.
- [docs/HOSTED_JUDGE_PATH.md](docs/HOSTED_JUDGE_PATH.md): hosted routes, deadlines and attribution.
- [docs/LIVE_PROBES.md](docs/LIVE_PROBES.md): 108 live and deterministic probes.
- [docs/MARKET_AND_PRICING.md](docs/MARKET_AND_PRICING.md): one external user run record, unit cost, proposed pricing and pilot.
- [docs/BUILDER_WORKFLOW_AND_PILOT.md](docs/BUILDER_WORKFLOW_AND_PILOT.md): reusable Cortensor builder pattern, pilot scorecard and approval gated outreach drafts.
- [docs/PROJECT_HISTORY.md](docs/PROJECT_HISTORY.md): detailed run chronology moved out of this README.
- [docs/VISUALS.md](docs/VISUALS.md): nine visuals and dashboard screenshots.
- [docs/TESTNET_ANCHOR.md](docs/TESTNET_ANCHOR.md): CKB testnet evidence anchor. Testnet only, not mainnet.

## Honest limitations

- Portal latency and capacity remain variable.
- Findings confirmation depth trails the strongest rival builds.
- Fresh holdout classification generalisation and question recall are weak.
- One external user run by Pax is recorded and pricing is untested.
- Maintainer review of the community entry and several upstream items remains pending.
- Free provider tiers impose rate, token and capacity limits that the relay, pacer, hedge and deadline logic bound but cannot remove.

Tonight update 19 Dec 2026: two fix pull requests are submitted separately, PR 1282 for issue 1275 and PR 1305 for issue 1304. Counted Portal quorum vote landed, request 2c141e3a7e234115, Portal docs vote counted in 64.888 seconds, completion chatcmpl-946, Gemini HTTP 503, single agreement not unanimous. Installable package repositter 0.2.0 is available from the repository with a five minute quickstart in docs/PACKAGE_QUICKSTART.md. Tests are 653 collected tests passing from 372 test functions. One external user run by Pax remains recorded, pricing untested.
