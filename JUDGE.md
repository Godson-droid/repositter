# Judge quickstart

Three minutes, no author machine and no GitHub write.

## Verify the evidence offline

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/verify_evidence.py
.venv/bin/python -m pytest -q
```

The verifier checks the SDK pin, 25 item scan, PR 1202 classify report,
record retry read back, propose hold with zero writes, approved resume with
one mock write and zero real writes, Portal 200/429/503 with usable JSON at max_tokens 512+ on retry,
21 findings, test count, current video, and the record proof artifact.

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

Demo: https://youtu.be/5-HeD0r-clk
Dashboard: https://godson-droid.github.io/repositter/
Findings: `FINDINGS.md`

Portal retry 2026-12-16: gemma4 max_tokens 512 chatcmpl-264 bug JSON, 1024 chatcmpl-607 docs JSON, 128 chatcmpl-43 empty finish_reason length.
