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
one mock write and zero real writes, Portal Gemma usable JSON at max_tokens 512 and 1024 (128 empty, earlier 429/503),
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

Demo: https://youtu.be/Fvsfp9UEep0
Dashboard: https://godson-droid.github.io/repositter/
Findings: `FINDINGS.md`
