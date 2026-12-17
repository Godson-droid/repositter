# Labelled benchmark

Closed issues from pytest-dev/pytest, pallets/flask, psf/requests, vercel/next.js, maintainer category
label as ground truth, labels stripped before classification, only
unambiguous single category labels kept. Model route is the Groq fallback
classifier; Portal Gemma is the primary pipeline route and is proven
separately in the Portal proof.

| Metric | Model | Keyword baseline |
| --- | --- | --- |
| Issues | 36 | 36 |
| Accuracy | 63.9% (23 of 36) | 50.0% |
| Latency mean | 1.648s | local |
| Latency p50 | 1.731s | local |
| Latency p95 | 2.112s | local |
| Tokens | 14573 in, 13833 out | 0 |
| Modelled cost per 1000 issues | $0.2913 | $0 |

Cost is modelled from returned token usage at $0.15
per million input and $0.6 per million output.
The run itself used a free tier, so this is a paid equivalent, not an
invoice. Errors count as wrong predictions; they are kept in the proof
rows, not dropped.

| Category | Support | Precision | Recall |
| --- | --- | --- | --- |
| bug | 16 | 0.7619 | 1.0 |
| feature | 8 | 0.4 | 0.25 |
| docs | 12 | 0.8333 | 0.4167 |
| question | 0 | 0.0 | None |

Question had no unambiguous closed examples in these repositories, so no
question accuracy is claimed. Ground truth is maintainer judgement, so
accuracy means agreement with maintainers.

## Multi repo scan

| Repo | Seconds | Fetched | Newest |
| --- | --- | --- | --- |
| openminion/openminion | 3.363 | 25 | 1230 |
| cortensor/community-projects | 2.85 | 25 | 234 |
| Godson-droid/repositter | 1.802 | 0 | None |

## Rerun

    python scripts/benchmark.py --labelled pytest-dev/pytest pallets/flask psf/requests vercel/next.js --per-class 4

## Live classify endpoint

    python scripts/classify_server.py --port 8765
    curl -s localhost:8765/health
    curl -s -X POST localhost:8765/classify -H 'Content-Type: application/json' -d '{"repo":"o/r","number":1,"title":"Crash on save","body":"Saving loses work"}'

Portal Gemma is used when CORTENSOR_API_KEY is set, otherwise Groq with
GROQ_API_KEY. The response carries route, latency, token usage and the
typed report. No key is echoed.
