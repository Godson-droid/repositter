# Demo runbook: RepoSitter in 1 to 5 minutes

Goal: one continuous screen recording that shows the problem, the agent
running on the OpenMinion SDK, memory working across runs, and the
approval gate holding a GitHub write. Target length about 3 minutes.

Current published demo (17 December 2026): https://youtu.be/6Ao9e7vKWUw
(2 minutes 24 seconds, captioned). Current proof state shown by the
repo: SDK `openminion==0.1.27`, 87 tests passing, 22 numbered findings
(F1 to F22), scan/classify/record/propose proven on 0.1.27 including
approved resume with exactly one mock write and zero real GitHub writes
(`runs/run-0127-propose-resume-proof/`), offline evidence verifier with
18 checks, and Portal/Gemma documented as F21 (signed in key created;
Low token budgets returned empty reasoning. Raising the budget fixed it: at max_tokens 512 Gemma returned usable bug JSON ({"label":"bug","confidence":0.95,"reason":"crash"}, chatcmpl-264) and at max_tokens 1024 it returned usable docs JSON (chatcmpl-607), while max_tokens 128 stayed empty with finish_reason length (chatcmpl-43). Usable Gemma classification is proven in the Portal playground. The pipeline now classifies through Portal Gemma when CORTENSOR_API_KEY is set in the environment (max_tokens floored at 512, one retry at 1024 on empty reasoning), with the delegated subagent as fallback on any Portal failure; without a key the subagent route runs as before. The key is never stored in this repo, the proof, or the bundle. Earlier 429 and 503 capacity responses remain part of finding F21.)

Multi router quorum and maintainer chat. Quorum classify votes Portal Gemma, Gemini and Groq independently and concurrently, preserves dissent and router failures, and reports per router latency; agreement is stated unanimous, majority, tie broken or single, with tie precedence Portal then Gemini then Groq. Maintainer chat answers grounded questions and can classify a pasted issue through the quorum; it can never approve or execute a GitHub write. Recorded run: four items, three unanimous, one Gemini HTTP 503 absorbed, no Portal key in that run stated plainly. See docs/QUORUM_CHAT.md and runs/quorum-chat/proof.json. Endpoints: POST /quorum and POST /chat beside POST /classify.

Benchmark: 90 labelled closed issues frozen before the run, maintainer label as ground truth with labels stripped before classification, containing the original 36 as a scored subset. V1 calibrated rubric ensemble reached 70.0 percent (62 of 90). A preregistered v2 capability remedy rubric reached 70.0 percent (63 of 90) against a 52.2 percent keyword baseline expanded, and 69.4 percent on the frozen 36, same model, every row counted. Feature recall rose 40.0 to 45.0 percent and remains the weak spot; docs recall 56.7 percent. See docs/BENCHMARK.md.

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
- Rate limited by the active provider route (Groq primary, Gemini and
  OpenRouter wired as earlier routes): switch to the committed artifacts
  (`runs/run-00-shakedown/`, `runs/probe-scan/`, and the 0.1.27 proof
  runs under `runs/run-0127-*/`) and record segments against those.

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
