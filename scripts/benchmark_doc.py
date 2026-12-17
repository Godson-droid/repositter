#!/usr/bin/env python3
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=json.loads((ROOT/'runs/benchmark/proof.json').read_text()); m=p['model']; b=p['keyword_baseline']; c=p['cost']
rows='\n'.join(f"| {r['repo']} | {r['seconds']} | {r['fetched']} | {r['newest']} |" for r in p['multi_repo_scan'])
cats='\n'.join(f"| {k} | {v['support']} | {v['precision']} | {v['recall']} |" for k,v in m['per_category'].items())
(ROOT/'docs/BENCHMARK.md').write_text(f'''# Labelled benchmark

Closed issues from {", ".join(p['labelled_repo'])}, maintainer category
label as ground truth, labels stripped before classification, only
unambiguous single category labels kept. Model route is the Groq fallback
classifier; Portal Gemma is the primary pipeline route and is proven
separately in the Portal proof.

| Metric | Model | Keyword baseline |
| --- | --- | --- |
| Issues | {m['n']} | {b['n']} |
| Accuracy | {m['accuracy']:.1%} ({m['correct']} of {m['n']}) | {b['accuracy']:.1%} |
| Latency mean | {m['latency_seconds']['mean']}s | local |
| Latency p50 | {m['latency_seconds']['p50']}s | local |
| Latency p95 | {m['latency_seconds']['p95']}s | local |
| Tokens | {m['prompt_tokens']} in, {m['completion_tokens']} out | 0 |
| Modelled cost per 1000 issues | ${c['per_1000_issues_usd']} | $0 |

Cost is modelled from returned token usage at ${c['input_usd_per_million']}
per million input and ${c['output_usd_per_million']} per million output.
The run itself used a free tier, so this is a paid equivalent, not an
invoice. Errors count as wrong predictions; they are kept in the proof
rows, not dropped.

| Category | Support | Precision | Recall |
| --- | --- | --- | --- |
{cats}

Question had no unambiguous closed examples in these repositories, so no
question accuracy is claimed. Ground truth is maintainer judgement, so
accuracy means agreement with maintainers.

## Multi repo scan

| Repo | Seconds | Fetched | Newest |
| --- | --- | --- | --- |
{rows}

## Rerun

    python scripts/benchmark.py --labelled pytest-dev/pytest pallets/flask psf/requests vercel/next.js --per-class 4

## Live classify endpoint

    python scripts/classify_server.py --port 8765
    curl -s localhost:8765/health
    curl -s -X POST localhost:8765/classify -H 'Content-Type: application/json' -d '{{"repo":"o/r","number":1,"title":"Crash on save","body":"Saving loses work"}}'

Portal Gemma is used when CORTENSOR_API_KEY is set, otherwise Groq with
GROQ_API_KEY. The response carries route, latency, token usage and the
typed report. No key is echoed.
''')
print('docs/BENCHMARK.md written')
