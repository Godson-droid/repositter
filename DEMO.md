# Demo runbook: RepoSitter in 1 to 5 minutes

Goal: one continuous screen recording that shows the problem, the agent
running on the OpenMinion SDK, memory working across runs, and the
approval gate holding a GitHub write. Target length about 3 minutes.

Current published demo (19 December 2026): https://youtu.be/sZb9w1C5e04
Final demo video, current on every surface: https://youtu.be/sZb9w1C5e04 Update clip: https://youtu.be/hotC7YjhW4I
(captioned). Current proof state shown by the
repo: SDK `openminion==0.1.27`, 653 collected tests passing from 372 test functions, 22 numbered findings
(F1 to F22), scan/classify/record/propose proven on 0.1.27 including
approved resume with exactly one mock write in that artifact
(`runs/run-0127-propose-resume-proof/`), plus one approved real write landed in the current 19 Dec 2026 proof on scratch issue 1, separate from the historical November documentation label write on scratch issue 3 (docs/REAL_WRITE_LANDED.md), offline evidence verifier with
28/28 checks, live probes 108/108 (docs/LIVE_PROBES.md), CI green, findings confirmation matrix in
docs/FINDINGS_CONFIRMATION_MATRIX.md, F2 filed as openminion issue
1275 after duplicate search (related 329 closed, 1159 distinct;
maintainer review narrowed F2, broad list invisibility withdrawn
because a repository qualified `skill list` exposes the pending skill
on 0.1.27, remaining narrow gap is default list and versionless lookup
returning no skills or `NOT_FOUND` without pointing to that view or
admission, evidence
https://github.com/openminion/openminion/issues/1275#issuecomment-7831659403,
no maintainer confirmation of the remaining gap claimed) Issues 1280 and 1281 were also filed upstream on 2026-12-18: https://github.com/openminion/openminion/issues/1280 covers memory key canonicalization guidance, and https://github.com/openminion/openminion/issues/1281 covers telemetry response shape and internal call stats. No maintainer confirmation is claimed for either. F16 silent no op success was filed as issue 1304 on 2026-12-19, making 5 filed upstream and 14 self reported., dashboard live first against the hosted service
https://repositter-classify.onrender.com (Portal Gemma configured first server side, Gemini
fallback, dashboard classify smoke 200 in 9.965s (dated 2026-12-18 smoke call; later 2026-12-19 calls 5.68s classify, 15.933s quorum, different calls) with Portal Gemma
Earlier Earlier Portal completion wait attempts on 19 Dec 2026 were three classify Gemini hedged wins around 65.7 to 66.3s with Portal not achieved, and Portal wait quorum grace exceeded after 70.848s with Portal not counted. A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false.
started first, Gemini hedged in after 5s and winning bug, and the
pending Portal attempt recorded hedged out rather than Portal success
or dissent; quorum, chat and closed loop 200 live; recorded replay is
the labelled fallback), and Portal/Gemma documented as F21 (signed in key created;
Low token budgets returned empty reasoning. Raising the budget fixed it: at max_tokens 512 Gemma returned usable bug JSON ({"label":"bug","confidence":0.95,"reason":"crash"}, chatcmpl-264) and at max_tokens 1024 it returned usable docs JSON (chatcmpl-607), while max_tokens 128 stayed empty with finish_reason length (chatcmpl-43). Usable Gemma classification is proven in the Portal playground. The pipeline now classifies through Portal Gemma when CORTENSOR_API_KEY is set in the environment (max_tokens floored at 512, one retry at 1024 on empty reasoning), with the delegated subagent as fallback on any Portal failure; without a key the subagent route runs as before. The key is never stored in this repo, the proof, or the bundle. Earlier 429 and 503 capacity responses remain part of finding F21.)

Multi router quorum and maintainer chat. Quorum classify votes Portal Gemma, Gemini and Groq independently and concurrently, preserves dissent and router failures, and reports per router latency; agreement is stated unanimous, majority, tie broken or single, with tie precedence Portal then Gemini then Groq. Maintainer chat answers grounded questions and can classify a pasted issue through the quorum; it can never approve or execute a GitHub write. Recorded run: four items, three unanimous, one Gemini HTTP 503 absorbed, no Portal key in that run stated plainly. See docs/QUORUM_CHAT.md and runs/quorum-chat/proof.json. Endpoints: POST /quorum and POST /chat beside POST /classify.

Benchmark: 90 labelled closed issues frozen before the run, maintainer label as ground truth with labels stripped before classification, containing the original 36 as a scored subset. V1 calibrated rubric ensemble reached 68.9 percent (62 of 90). A preregistered v2 capability remedy rubric reached 70.0 percent (63 of 90) against a 52.2 percent keyword baseline expanded, and 69.4 percent on the frozen 36, same model, every row counted. Feature recall rose 40.0 to 45.0 percent and remains the weak spot; docs recall 56.7 percent. See docs/BENCHMARK.md. V3 boundary adjudication was preregistered and published as a negative result at 68.9 percent with feature recall unchanged at 45.0 percent, so v2 stays default; secondary category capture records the docs enhancement boundary for maintainer approval, and quorum deadline mode bounds Portal latency. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent, docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands. V6 symptom stated maintainer question, preregistered before any v6 fetch, learned larger disjoint symptom taxonomy profiles from 2000 recent closed issues per repository and ran a fresh holdout of 56 issues in new repositories. Profiles showed symptom stated history is bug dominated, four promotions fired, one helped and three hurt, and free tier caps across Gemini, Groq and OpenRouter left the later completion pass at 33 of 56 rows completed with 23 errors counted wrong, accuracy 35.7 percent and question recall 8.3 percent on that proof. V6 is an infrastructure blocked negative result, question recall 9.5 percent from v5 is not fixed, docs 61.5 percent and latency improvement from v5 stand, prior default stands, rerun resumes error rows only. V7 repo label semantics preregistered: fresh holdout 54, question recall 43.3 percent, secondary question recall 73.3 percent, docs guard exploratory accuracy 50.0 percent, maintainer correction learning on approval. V8 fresh guard confirmation neutral across 103 rows in 16 fresh repositories, guard never fired and remained unconfirmed at that time. V13 guard confirmation, preregistered before fetch, ran 160 fresh rows across 16 repositories with no organisation overlap: current v10 with the question intent guard scored 89 of 160 (55.6 percent) against legacy guard off 86 of 160, prior default 83 of 160 and keyword 82 of 160. Question hits held at 11 of 20 while question false positives fell from 22 to 17, paired discordant 3 to 0, so the preregistered decision rule confirms the guard. Absolute accuracy stays modest and feature recall is 41.8 percent, stated plainly.

## Closure sprint demo note

The dashboard now includes a Portal completion toggle. Default classify hedges Gemini after 5 seconds for latency. Completion mode waits 80 seconds and starts Portal at 768 tokens before hedging, queues Portal classify one at a time, and records the actual winner in the attempt ledger. Do not describe completion mode as hosted Portal success unless a live call returns winner route portal-gemma with a completion identifier.

## Before recording

1. Terminal in `~/workspace/cortensor/repositter`, font large enough to
   read on video (16pt+), dark theme.
2. Make sure the one-time setup is done (README): venv with
   `openminion==0.1.27`, `.openminion/agents.json` generated, rubric
   skill admitted (`openminion skill list` shows `triage_rubric`
   verified).
3. Have these tabs open in a browser:
   - https://github.com/openminion/openminion/issues (the target repo)
   - https://github.com/Godson-droid/repositter-scratch/issues (the
     scratch repo used for the gate proof)
4. Check the free-tier headroom: the demo's live run costs roughly 25
   to 30 model requests. If the day's budget is short, record segments
   1, 2 and 4 against the committed artifacts in `runs/` and only the
   scratch segment live.
5. Kill any stale daemon so the recording starts clean:
   `pkill -f openminion.daemon` (ignore "no process" errors).

## Shot list

### 0:00 to 0:25 — The problem (talking head or terminal text)

Say: "Maintainers drown in untriaged issues. RepoSitter is a triage
agent on the OpenMinion SDK. It reads a repo's open issues and PRs,
skips the ones it already triaged in earlier runs, classifies the new
ones, and never writes to GitHub without a human saying yes."

Show the target repo's issues tab (25 open items) for a few seconds.

### 0:25 to 0:45 — The project shape

```bash
ls
sed -n 1,30p repositter.toml
```

Point out: target repo and the single pinned free model are config
values. Then:

```bash
OPENMINION_HOME=$PWD .venv/bin/openminion skill list
OPENMINION_HOME=$PWD .venv/bin/openminion doctor | head -8
```

Expected: skill `triage_rubric | triage-rubric | verified`; doctor
shows config, storage and provider OK. Say: "The triage rubric is an
OpenMinion skill. It had to be ingested and admitted before the agent
could load it; that story is in FINDINGS."

### 0:45 to 1:45 — Run 1 live

```bash
.venv/bin/python run.py --run-name demo-01 --max-items 2
```

While it runs, narrate the four stages as the console prints them:
scan (skill, fetch, memory search), classify (delegated subagent),
record (memory writes), propose (the write is prepared). When it
finishes:

```bash
cat runs/demo-01/reports.md
```

Expected: two typed reports with category, priority, summary,
suggested labels and next action. Then show the gate artifact:

```bash
cat runs/demo-01/approval_held.json
```

Say: "The agent wanted to apply this label. The policy engine paused
the run. Nothing was written to GitHub."

### 1:45 to 2:20 — Run 2: memory skips everything

```bash
.venv/bin/python scripts/scan_probe.py
```

Expected output: `already_triaged_numbers` now includes the items from
run 1 (and #759 from the shakedown run). Say: "Same repo, new session.
The only reason it skips these is persistent memory. That is the whole
point of a sitter: it remembers what it already looked at."

### 2:20 to 3:00 — The approval gate, executed on a scratch repo

```bash
.venv/bin/python run.py --target Godson-droid/repositter-scratch \
  --run-name demo-scratch --max-items 1 --approve-write
```

Narrate: "Same gate, but this time I approve. Watch the run pause,
resume on the same thread, and the write execute." Then cut to the
scratch repo's issues tab and refresh: the label is on the issue.
Back in the terminal:

```bash
cat runs/demo-scratch/approval_resumed.json
```

### 3:00 to 3:20 — Close

```bash
grep -c chat/completions runs/relay.log
```

Say: "Every model request is counted in the relay log, because on a
free tier the budget is real: one run costs far more requests than its
visible tool calls, thanks to runtime-internal helper calls. All of
that, plus twenty two findings with reproductions, is in FINDINGS.md."

## If a live run misbehaves on camera

- `EMPTY_PROVIDER_RESPONSE`: a stale relay or daemon is running.
  Kill python processes on port 8377 and any `openminion.daemon`,
  then rerun.
- Scan validation error in the summary: the salvage path usually
  recovers the JSON; the artifacts still land in `runs/<name>/`.
  Narrate it honestly; it is finding F5 in FINDINGS.md.
- Rate limited by the active provider route (Portal Gemma configured first server side for
  classify when keyed, with Groq, Gemini and OpenRouter wired for
  agent, quorum and fallback paths): switch to the committed artifacts
  (`runs/run-00-shakedown/`, `runs/probe-scan/`, and the 0.1.27 proof
  runs under `runs/run-0127-*/`) and record segments against those.

Tonight update 19 Dec 2026: two fix pull requests are submitted separately, PR 1282 for issue 1275 and PR 1305 for issue 1304. Counted Portal quorum vote landed, request 2c141e3a7e234115, Portal docs vote counted in 64.888 seconds, completion chatcmpl-946, Gemini HTTP 503, single agreement not unanimous. Installable package repositter 0.2.0 is available from the repository with a five minute quickstart in docs/PACKAGE_QUICKSTART.md. Tests are 653 collected tests passing from 372 test functions. One external user run by Pax remains recorded, pricing untested.
