# Judge quickstart

Three minutes, no author machine and no GitHub write. Update clip: https://youtu.be/hotC7YjhW4I

## Decision evidence first

RepoSitter is for Cortensor builders who need an accountable queue agent: OpenMinion memory diff, Portal Gemma configured first server side with Gemini hosted hedge fallback, quorum dissent, approval gated writes and effect verification. Evidence: 653 collected tests passing, verifier 28/28, live probes 108/108, one approved real write landed in the current 19 Dec proof, separate from the historical November scratch label proof, and 22 findings at 1 confirmed merged, 5 filed upstream, 14 self reported and 2 historical. Limits stay explicit: a genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false, fresh holdout generalisation weak, one external user run recorded 19 Dec 2026 (Pax, no sign in, no writes, docs/EXTERNAL_USER_RUN_2026_12_19.md), pricing untested, no revenue, Alex Chernysh not counted as a user.

## Verify the evidence offline

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/verify_all.py
# uv equivalent: uv sync --group dev && uv run python scripts/verify_all.py
```

One timed command (about ten seconds) checks the three proof runs,
runs the evidence verifier three times for identical output, the
Portal scenario matrix, approval artifact hashes, and the test suite.
The verifier checks the SDK pin, 25 item scan, PR 1202 classify report,
record retry read back, propose hold with zero writes, approved resume with
one mock write and zero real writes in that artifact, plus one approved real write landed in the current 19 Dec 2026 proof on scratch issue 1, separate from the historical November documentation label write on scratch issue 3 (docs/REAL_WRITE_LANDED.md), Portal Gemma usable JSON at max_tokens 512 and 1024 (128 empty, earlier 429/503),
22 findings, test count, current video, Portal classify route,
  live judge demo proof, and the record proof artifact.

## Run it with your own Groq key

```bash
export GROQ_API_KEY=your_key_here
.venv/bin/python scripts/judge_setup.py --provider groq
.venv/bin/python run.py --run-name judge-01 --max-items 1 --no-propose
```

Setup merges `config/agents.example.json` into the generated OpenMinion
config, admits the rubric skill, and runs doctor. The relay reads
`GROQ_API_KEY` from the environment on a public clone. `--no-propose`
keeps the first judge run read only on GitHub. Remove it only against a
repository you own; the write still pauses for approval unless
`--approve-write` is also supplied.

## Live judge demo (one minute, no GitHub write)

```bash
.venv/bin/python scripts/live_judge_demo.py
# with a Portal key, the classify step is real Gemma inference:
CORTENSOR_API_KEY=your_key_here .venv/bin/python scripts/live_judge_demo.py --require-portal
```

It fetches open items live, reads Portal health live, classifies the
newest item through the pipeline Portal route (max_tokens 512), and
proves the 503 fallback contract. Without a key the classify step is
a labelled stub replay of the exact request shape; the proof at
`runs/run-live-judge-demo/proof.json` says which happened.

Demo: https://youtu.be/sZb9w1C5e04
Dashboard: https://godson-droid.github.io/repositter/
Findings: `FINDINGS.md`

Hosted live judge path is live at
https://repositter-classify.onrender.com and the Pages dashboard
https://godson-droid.github.io/repositter/ defaults to it with no query
parameter: health, Classify live, Run quorum live, maintainer chat and
the closed loop moat flow are live first, recorded replay is the labelled
fallback. Portal Gemma is primary and Gemini is the configured fallback,
with keys held only in the Render environment; Groq is not configured on
the hosted service. Live smoke on 2026-12-18: health 200 live with
portal-gemma and gemini present; dashboard classify 200 in 9.965s (dated 2026-12-18 smoke call; later 2026-12-19 calls 5.68s classify, 15.933s quorum, different calls).
Earlier Portal completion wait attempts on 19 Dec 2026 were three classify Gemini hedged wins around 65.7 to 66.3s with Portal not achieved, and Portal wait quorum grace exceeded after 70.848s with Portal not counted. A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false.
Portal Gemma started first, Gemini hedged in after 5s and won with
bug, and the pending Portal attempt was recorded hedged out, not as
Portal success or dissent. Quorum, chat and closed loop routes also
returned 200 live in hosted smoke, with fallback attribution preserved
where Gemini carried the verdict. Proof state: 653 collected tests passing,
offline evidence verifier 28/28, live probes 108/108, CI green
on main. Deploy pack: docs/HOSTED_JUDGE_PATH.md. Local route
remains `python3 scripts/classify_server.py --port 8765`.
Findings confirmation matrix: docs/FINDINGS_CONFIRMATION_MATRIX.md
(1 maintainer confirmed with merged fix, 5 filed upstream without
maintainer confirmation, issues 1230, 1275, 1280, 1281 and 1304, 14 self
reported, 2 historical). Findings arithmetic: 1 confirmed (F9) + 5 filed findings (F2, F4, F7, F8 and F16) + 14 self reported (including compound F19) + 2 historical = 22. The five filed findings sit across four issues because F4 and F8 share issue 1281; a fifth filed issue, 1230, covers only the invented tool mechanism component of compound F19, so five filed issues touch six finding labels without double counting F19. F2 was filed
as [openminion issue 1275](https://github.com/openminion/openminion/issues/1275)
after duplicate search; related issue 329 is closed and issue 1159 is
distinct. Maintainer review narrowed F2 and the broad list invisibility
claim is withdrawn: a repository qualified `skill list` exposes the
pending skill on 0.1.27. The remaining narrow gap is the default list
and versionless show, validate and debug lookup returning no skills or
`NOT_FOUND` without pointing to the repository qualified view or the
admission step:
https://github.com/openminion/openminion/issues/1275#issuecomment-7831659403
No maintainer confirmation of the remaining gap is claimed. Issues 1280 and 1281 were also filed upstream on 2026-12-18: https://github.com/openminion/openminion/issues/1280 covers memory key canonicalization guidance, and https://github.com/openminion/openminion/issues/1281 covers telemetry response shape and internal call stats. No maintainer confirmation is claimed for either. F16 silent no op success was filed as issue 1304 on 2026-12-19, making 5 filed findings across four issues, plus issue 1230 for the compound F19 component, and 14 self reported including compound F19. Offline
evidence verifier: 28/28. Live probes: 108/108 in 9 clusters (docs/LIVE_PROBES.md), tiers separated into live network, local live server, local deterministic and recorded.
Another upstream issue filed: [openminion issue 1230](https://github.com/openminion/openminion/issues/1230), with maintainer narrowing accepted on the issue and redacted relay evidence replied, no reconstruction, no paid rerun. Benchmark: docs/BENCHMARK.md, 90 labelled closed issues frozen before the run, v2 capability remedy ensemble, preregistered before its run, 70.0 percent accuracy (63 of 90) against 52.2 percent keyword baseline, up from v1 68.9 percent; frozen 36 subset 69.4 percent; feature recall 45.0 percent remains the weak spot. V3 boundary adjudication was preregistered and published as a negative result at 68.9 percent with feature recall unchanged at 45.0 percent, so v2 stays default; secondary category capture records the docs enhancement boundary for maintainer approval, and quorum deadline mode bounds Portal latency. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent, docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands. V6 symptom stated maintainer question, preregistered before any v6 fetch, learned larger disjoint symptom taxonomy profiles from 2000 recent closed issues per repository and ran a fresh holdout of 56 issues in new repositories. Profiles showed symptom stated history is bug dominated, four promotions fired, one helped and three hurt, and free tier caps across Gemini, Groq and OpenRouter left the later completion pass at 33 of 56 rows completed with 23 errors counted wrong, accuracy 35.7 percent and question recall 8.3 percent on that proof. V6 is an infrastructure blocked negative result, question recall 9.5 percent from v5 is not fixed, docs 61.5 percent and latency improvement from v5 stand, prior default stands, rerun resumes error rows only. V7 repo label semantics preregistered: fresh holdout 54, question recall 43.3 percent, secondary question recall 73.3 percent, docs guard exploratory accuracy 50.0 percent, maintainer correction learning on approval. V8 fresh guard confirmation neutral across 103 rows in 16 fresh repositories, guard never fired and remained unconfirmed at that time. V13 guard confirmation, preregistered before fetch, ran 160 fresh rows across 16 repositories with no organisation overlap: current v10 with the question intent guard scored 89 of 160 (55.6 percent) against legacy guard off 86 of 160, prior default 83 of 160 and keyword 82 of 160. Question hits held at 11 of 20 while question false positives fell from 22 to 17, paired discordant 3 to 0, so the preregistered decision rule confirms the guard. Absolute accuracy stays modest and feature recall is 41.8 percent, stated plainly.

Quorum and chat: docs/QUORUM_CHAT.md. POST /quorum votes Portal
Gemma, Gemini and Groq concurrently with dissent and latency kept;
POST /chat answers grounded maintainer questions and never executes a
write. Recorded proof runs/quorum-chat/proof.json: four items, three
unanimous, one Gemini 503 absorbed, no Portal key in that run stated
plainly. 653 collected tests passing.

Closed loop moat, one minute, no key and no GitHub write:
`.venv/bin/python scripts/moat_proof.py` runs profile, quorum dissent
and deadline, secondary proposal, chat correction learning, approval
gate hold, benchmark negatives and multi repo probes as one hash
chained loop. Recorded and injected legs are labelled in
runs/moat-closed-loop/proof.json; rival gaps, dashboard copy and the
video script are in docs/MOAT_CLOSED_LOOP.md.

Visuals: docs/VISUALS.md (proof at a glance, findings matrix, closed loop, hosted classify 9.965s (dated 2026-12-18 smoke call; later 2026-12-19 calls 5.68s classify, 15.933s quorum, different calls) hedge after 5s, dashboard screenshots). Market, proposed pricing and the 15 minute external maintainer pilot, one external user run stated in docs/EXTERNAL_USER_RUN_2026_12_19.md, pricing untested: docs/MARKET_AND_PRICING.md. Review deductions, closed and unclosable: docs/REVIEW_DEDUCTIONS_CLOSURE.md.

Testnet anchor: closed loop evidence chain head anchored on Nervos CKB testnet, tx 0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, explorer https://testnet.explorer.nervos.org/transaction/0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, details docs/TESTNET_ANCHOR.md. Testnet only, not mainnet, not Aevum.

Tonight update 19 Dec 2026: two fix pull requests are submitted separately, PR 1282 for issue 1275 and PR 1305 for issue 1304. Counted Portal quorum vote landed, request 2c141e3a7e234115, Portal docs vote counted in 64.888 seconds, completion chatcmpl-946, Gemini HTTP 503, single agreement not unanimous. Installable package repositter 0.2.0 is available from the repository with a five minute quickstart in docs/PACKAGE_QUICKSTART.md. Tests are 653 collected tests passing from 372 test functions. One external user run by Pax remains recorded, pricing untested.
