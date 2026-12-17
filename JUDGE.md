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
22 findings, test count, current video, quorum chat, upstream issue 1230, publish message, Portal classify route,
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
Second upstream issue filed: [openminion/openminion#1230](https://github.com/openminion/openminion/issues/1230); maintainer J (wireindevice) accepted the narrowing to the internal/subagent tool-surface question and the redacted evidence was replied on the issue. Benchmark: docs/BENCHMARK.md, 90 labelled closed issues frozen before the run, calibrated ensemble 68.9 percent accuracy against 52.2 percent keyword baseline; frozen 36 subset 66.7 percent against 63.9 percent plain control on the same model.

Quorum and chat: docs/QUORUM_CHAT.md. POST /quorum votes Portal
Gemma, Gemini and Groq concurrently with dissent and latency kept;
POST /chat answers grounded maintainer questions and never executes a
write. Recorded proof runs/quorum-chat/proof.json: four items, three
unanimous, one Gemini 503 absorbed, no Portal key in that run stated
plainly. 80 tests passing.
