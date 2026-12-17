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

Demo: https://youtu.be/XEXhUsdk2YQ
Upstream issue already filed: https://github.com/openminion/openminion/issues/1230 (Groq tool names leaking into submit_output-only internal calls).
Dashboard: https://godson-droid.github.io/repositter/
Findings: `FINDINGS.md`

Dashboard interactive demo: recorded live items, Portal route replay,
typed verdict and approval hold, with recorded replay stated plainly.
Second upstream candidate: docs/upstream-issue-candidate.md, not filed.
