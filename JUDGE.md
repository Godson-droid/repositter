# Judge quickstart

Three minutes, no author machine and no GitHub write.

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
one mock write and zero real writes, Portal Gemma usable JSON at max_tokens 512 and 1024 (128 empty, earlier 429/503),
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

Demo: https://youtu.be/6Ao9e7vKWUw
Dashboard: https://godson-droid.github.io/repositter/
Findings: `FINDINGS.md`

Dashboard interactive demo: recorded live items, Portal route replay,
typed verdict and approval hold, with recorded replay stated plainly.
Second upstream issue filed: [openminion issue 1230](https://github.com/openminion/openminion/issues/1230), with maintainer narrowing accepted on the issue and redacted relay evidence replied, no reconstruction, no paid rerun. Benchmark: docs/BENCHMARK.md, 90 labelled closed issues frozen before the run, v2 capability remedy ensemble, preregistered before its run, 70.0 percent accuracy (63 of 90) against 52.2 percent keyword baseline, up from v1 70.0 percent; frozen 36 subset 69.4 percent; feature recall 45.0 percent remains the weak spot.

Quorum and chat: docs/QUORUM_CHAT.md. POST /quorum votes Portal
Gemma, Gemini and Groq concurrently with dissent and latency kept;
POST /chat answers grounded maintainer questions and never executes a
write. Recorded proof runs/quorum-chat/proof.json: four items, three
unanimous, one Gemini 503 absorbed, no Portal key in that run stated
plainly. 87 tests passing.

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
