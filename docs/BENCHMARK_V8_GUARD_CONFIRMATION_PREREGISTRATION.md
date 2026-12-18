# V8 fresh confirmation of the v7 docs guard, preregistered 18 December 2026

Written before any v8 profile fetch, holdout fetch or scoring.
Publish the result in local docs and proof regardless of outcome.
No publish to any live surface is authorised by this document.

## Question

The v7 guard amendment was written after v7 scoring: never
promote question over a docs primary on the docs surface, and
no secondary question proposal for a docs primary on that
surface. On the same v7 holdout it moved accuracy 42.6 to
50.0 percent (27 of 54) and docs recall 33.3 to 66.7 percent
(8 of 12), question recall unchanged at 43.3 percent (13 of
30). That is exploratory. This run tests the guard on
entirely fresh repositories and issues.

## Fresh repositories, fixed in advance

eslint/eslint, jupyterlab/jupyterlab, webpack/webpack,
prometheus/prometheus, docker/compose, ansible/ansible,
home-assistant/core, ant-design/ant-design.

None of these repositories appears in any prior benchmark
proof, dataset, profile or preregistration file in this
repository, checked locally before this document was written.
Prior scored and profile repositories were pytest, flask,
requests, next.js, fastapi, httpx, svelte, vue, pydantic,
sqlalchemy, rich, mypy, numpy, pandas, sympy, celery,
aiohttp, redis-py, scikit-learn, matplotlib, urllib3,
django, ruff, react, pytorch, rust, go, node, deno and
TypeScript. Fresh repositories make issue overlap with prior
scored and profile sets impossible by construction; the
runner also asserts no fresh repository slug occurs in prior
benchmark artifacts.

## Method, fixed in advance

Same label map, label queries, profile scan and holdout
selection as v7: closed issues only, single unambiguous
maintainer category, labels stripped before classification,
up to 6 per category per repository, chronological search
order, zero or low yield is an enumeration limit and is not
filled by loosening the map or adding repositories after
fetch. Profile history per repository: up to 200 updated
plus 200 created closed issues through the GitHub search
endpoint, single mapped category rows only, holdout excludes
every profile sampled number.

Base vote is the deterministic v5 signal classifier, the
same route the v7 holdout actually used, because model free
tier caps were exhausted then and the guard is a deterministic
taxonomy layer. Route is recorded per row. No model call is
made, so no provider cap can distort the comparison and no
latency or cost claim is made from this run.

Three classifiers are scored on the identical rows:
base vote, v7 unguarded (secondary question proposal and
promotion with the docs guard disabled), and v7 guarded
(current product behaviour, guard enabled). The only
difference between unguarded and guarded is the docs guard.
Promotions, guard blocked promotions with their truth, and
every row prediction are recorded in the proof.

## Decision rule, fixed in advance

The guard is confirmed only if all of these hold:
at least one promotion is blocked by the guard; at least one
blocked row has docs truth, so the guard strictly helps;
guarded accuracy is at or above unguarded accuracy; guarded
docs recall is at or above unguarded docs recall; guarded
question recall is at or above unguarded question recall.

If no promotion is blocked, or blocked rows help no docs
row, the result is neutral or inconclusive, not confirmed,
however good the headline numbers look. If guarded accuracy,
docs recall or question recall falls below unguarded, the
guard fails fresh confirmation and that negative is
published beside the exploratory v7 result, which is not
replaced or hidden.

Secondary question recall, keyword baseline, per category
support, precision and recall, and repository yield are
reported for all three classifiers. No repository name rule,
no holdout label learning, no gate tuning on holdout titles,
no row dropped.
