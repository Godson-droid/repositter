# Labelled benchmark

## Read this first: which number means what

The strongest number below is not a fresh holdout number.
Frozen set and fresh holdout results are different evidence
and must not be quoted interchangeably. Routes also differ
between runs, so accuracies across rows are not a league
table. Weak holdouts are listed here, not buried.

| Evidence | Set | Accuracy | Status |
| --- | --- | --- | --- |
| V4 taxonomy promotion | frozen expanded 90, exploratory after amendment | 81.1% (73 of 90), feature recall 95.0% (19 of 20) | strongest, not untouched |
| V2 rubric ensemble | frozen expanded 90, preregistered | 70.0% (63 of 90) | default rubric |
| V4 fresh holdout | 33 issues, new repositories | 48.5% (16 of 33), docs recall 40.0%, question recall 20.0% | weak, published |
| V5 fresh holdout | 75 issues, six new repositories | 53.3% (40 of 75), docs recall 61.5%, question recall 9.5% | mixed negative |
| V6 fresh holdout | 56 issues, new repositories | 35.7% (20 of 56), 23 errors counted wrong | infrastructure blocked negative |
| V7 fresh holdout | 54 issues, new repositories, deterministic base | 42.6% preregistered, 50.0% (27 of 54) with exploratory docs guard, question recall 43.3% (13 of 30) | guard exploratory |
| V8 guard confirmation | 66 plus 37 issues, 16 fresh repositories, deterministic base | 42.4% (28 of 66) and 40.5% (15 of 37), guard never fired | neutral, guard unconfirmed at that time, superseded by V13 confirmation |
| V9 learned profile classifier | 20 issues, 8 fresh repositories, deterministic naive Bayes | 55.0% (11 of 20) against 80.0% current on identical rows, no question support | negative, published |
| V10 docs and question repair | 22 plus 34 issues, 16 fresh repositories, deterministic signals plus two route promotion | attempt 1 77.3% (17 of 22) against 59.1% current, no question support; attempt 2 32.4% (11 of 34) against 29.4% current, docs recall 75.0%, question recall 50.0%, feature recall 0.0% | mixed, attempt 2 negative |
| V11 two model ensemble | 43 issues, fresh repositories, Gemini plus Groq | 27.9% (12 of 43) against 58.1% deterministic signal on identical rows, caps collapsed | infrastructure blocked negative |
| V12 deterministic fresh holdout | 21 issues yielded from 8 preregistered fresh repositories | signal v5 38.1% (8 of 21), keyword 42.9% (9 of 21), question recall 0.0% primary and 66.7% secondary | negative, yield and decision rule failed |
| V13 guard confirmation | 160 issues, 16 fresh repositories, no organisation overlap, deterministic arms | guard on 55.6% (89 of 160), guard off 53.8% (86 of 160), prior default 51.9% (83 of 160), keyword 51.3% (82 of 160), question recall 55.0% (11 of 20) | guard confirmed by preregistered rule |

Closed issues from pytest-dev/pytest, pallets/flask, psf/requests and
vercel/next.js. Ground truth is a single unambiguous maintainer category
label; labels are stripped before classification, so the classifier sees
only title and body. Errors count as wrong. No rows are dropped and no
result is cherry picked: the expanded set was frozen before the upgraded
run, and it contains the exact original frozen 36 as a scored subset.

## Upgraded classifier

The upgrade is a maintainer intent rubric plus an ensemble. The rubric
classifies by what change would close the issue: docs when documentation,
examples, clarification or endorsement is the primary remedy, feature
when a new or changed capability is requested, bug only when existing
promised behaviour is reproducibly wrong, and question only when no
change is requested. A calibrated model vote is checked against
deterministic intent signals; disagreement goes to a second model
adjudication with the rubric. Every vote is recorded in the proof rows.
21 of 90 expanded rows were adjudicated.

Route note, stated plainly: Groq free tier caps blocked both
gpt-oss-120b and gpt-oss-20b during this run, so the upgraded run and
its plain control both used Gemini gemini-3.5-flash-lite. The plain
control on the same model and frozen set isolates the rubric and
ensemble effect. Portal Gemma remains the primary pipeline route and is
proven separately in the Portal proof.

## Results

| Set | Classifier | Accuracy | Keyword baseline |
| --- | --- | --- | --- |
| Frozen 36, original | plain, Groq gpt-oss-120b | 63.9% (23 of 36) | 50.0% |
| Frozen 36, control | plain, Gemini flash lite | 63.9% (23 of 36) | 50.0% |
| Frozen 36, upgraded | calibrated ensemble, Gemini flash lite | 66.7% (24 of 36) | 50.0% |
| Expanded 90, upgraded | calibrated ensemble, Gemini flash lite | 68.9% (62 of 90) | 52.2% |

Expanded support: bug 40, feature 20, docs 30, question 0. Question had
no unambiguous closed examples in these repositories, so no question
accuracy is claimed.

| Category | Support | Precision | Recall |
| --- | --- | --- | --- |
| bug | 40 | 0.837 | 0.900 |
| feature | 20 | 0.471 | 0.400 |
| docs | 30 | 0.600 | 0.600 |
| question | 0 | None | None |

Frozen subset recall moved where the rubric aimed: docs recall rose from
41.7% plain to 66.7% upgraded. Feature recall stayed 37.5% on the frozen
set and is 40.0% expanded; that is the honest weak spot. Several
expanded feature misses are Next.js issues titled as documentation but
labelled enhancement by maintainers, which is ground truth noise a judge
can inspect row by row in the proof. Bug recall is 90.0% expanded,
down from the original frozen 100%, because the larger set is harder.

Latency expanded: mean 7.617s, p50 5.510s, p95 26.765s. This includes
ensemble adjudication and free tier retry waits, so it is slower than
the original single call run and is reported as measured, not cleaned.
Tokens expanded: 67,480 in, 18,754 out. Modelled cost $0.2375 per 1000
issues at $0.15 per million input and $0.60 per million output, the
same caller supplied rates as the original run. The run used a free
tier, so this is a modelled paid equivalent, not an invoice.

Proof files: runs/benchmark/proof-expanded90.json (upgraded, with frozen
subset scored inside), runs/benchmark/proof-frozen36-plain-gemini.json
(plain control), runs/benchmark/proof-frozen36-original.json (original),
dataset manifests beside them. Checkpoint files record the resumed run;
completed rows were never reclassified.

## V2 capability remedy rubric, preregistered

V1 feature recall 40.0 percent was the weak spot, so a v2 rubric was
preregistered in docs/BENCHMARK_V2_PREREGISTRATION.md before any v2
call: capability remedy decision tree (bug when promised behaviour is
wrong, feature when closing needs a capability, option, support, API
or behaviour change even under a Docs title, docs only when the remedy
is text alone), general capability signal verbs, and adjudication on
the docs feature boundary. One shot over the full frozen expanded 90,
same provider and model, Gemini gemini-3.5-flash-lite, errors counted
wrong, no rows dropped, 30 rows adjudicated including 6 boundary
triggers. Stated plainly: v1 misses were inspected before writing v2,
so this is not an untouched holdout claim.

| Set | Classifier | Accuracy | Keyword baseline |
| --- | --- | --- | --- |
| Expanded 90, v2 | capability remedy ensemble, Gemini flash lite | 70.0% (63 of 90) | 52.2% |
| Frozen 36, v2 | capability remedy ensemble, Gemini flash lite | 69.4% (25 of 36) | 50.0% |

| Category | Support | Precision | Recall |
| --- | --- | --- | --- |
| bug | 40 | 0.841 | 0.925 |
| feature | 20 | 0.500 | 0.450 |
| docs | 30 | 0.630 | 0.567 |
| question | 0 | 0.000 | None |

The preregistered decision rule passed: accuracy did not fall (68.9 to
70.0 percent), feature recall rose (40.0 to 45.0 percent, frozen 37.5
to 50.0 percent), docs recall stayed above the 50 percent floor (60.0
to 56.7 percent). V2 is therefore the default rubric; v1 stays
selectable with --rubric v1 and its proof is untouched. The gain is
modest, one net row expanded, and feature recall remains the weak
spot: 10 of 11 remaining feature misses are Next.js issues titled as
documentation but labelled enhancement by maintainers, inspectable row
by row in runs/benchmark/proof-expanded90-v2.json.

Latency v2 expanded: mean 5.500s, p50 3.798s, p95 23.327s. Tokens
74,399 in, 20,218 out. Modelled cost $0.2588 per 1000 issues at the
same stated rates, free tier, not an invoice. Repeat multi repo scan
in the v2 proof succeeded: openminion 25 fetched newest 1244,
community-projects 25 newest 237, repositter 0.

Rerun v2:

    python scripts/benchmark.py --dataset runs/benchmark/dataset-expanded90.json --frozen-manifest runs/benchmark/dataset-frozen36-manifest.json --classifier calibrated-ensemble --rubric v2 --provider gemini --model gemini-3.5-flash-lite --sleep 2 --checkpoint runs/benchmark/checkpoint-expanded90-v2.jsonl --out runs/benchmark/proof-expanded90-v2.json

## V3 boundary adjudication, preregistered, negative result published

V3 was preregistered in docs/BENCHMARK_V3_PREREGISTRATION.md before
any v3 call: docs feature boundary adjudication in both directions,
enhancement semantics in the adjudicator only, no repository specific
rule, latency caps, one shot over the full frozen expanded 90, same
provider and model, publish regardless. Audit behind it: all 10 docs
predicted feature misses in v2 are Docs titled vercel/next.js issues
labelled improvement whose bodies mostly ask for documentation text
to be corrected, while docs truth elsewhere includes capability
requests carrying a documentation label. Taxonomy differs by
repository; remedy alone cannot see that axis.

| Set | Classifier | Accuracy | Keyword baseline |
| --- | --- | --- | --- |
| Expanded 90, v3 | boundary adjudication ensemble, Gemini flash lite | 68.9% (62 of 90) | 52.2% |
| Frozen 36, v3 | boundary adjudication ensemble, Gemini flash lite | 66.7% (24 of 36) | 50.0% |

| Category | Support | Precision | Recall |
| --- | --- | --- | --- |
| bug | 40 | 0.818 | 0.900 |
| feature | 20 | 0.474 | 0.450 |
| docs | 30 | 0.630 | 0.567 |
| question | 0 | None | None |

Decision rule failed: accuracy fell below v2 70.0 percent and feature
recall did not rise above 45.0 percent, although docs recall stayed
above the 50 percent floor at 56.7 percent. V2 therefore stays the
default rubric and v3 is published as a negative result, proof in
runs/benchmark/proof-expanded90-v3.json beside v1 and v2, checkpoint
in runs/benchmark/checkpoint-expanded90-v3.jsonl. Latency v3 mean
12.450s, p50 7.579s, p95 37.655s, worse than v2 despite the caps,
because extra boundary adjudication and retry waits dominate; that
tradeoff is stated, not cleaned. Tokens 75,826 in, 20,034 out,
modelled $0.2599 per 1000 at the same stated rates, free tier.

Product fix that does not game the score: the ensemble now records a
secondary category on the docs feature boundary, primary docs with
secondary feature for Docs titled enhancement issues and the reverse
for capability issues with documentation signals, so the held
proposal can carry both taxonomy axes for maintainer approval.
Secondary capture is not claimed as benchmark recall. Hidden weak
spots audit: docs/HIDDEN_WEAK_SPOTS_AUDIT.md. Quorum deadline mode
bounds Portal latency in chat classify, recorded as a deadline
exceeded vote, never dropped silently.

Rerun v3:

    python scripts/benchmark.py --dataset runs/benchmark/dataset-expanded90.json --frozen-manifest runs/benchmark/dataset-frozen36-manifest.json --classifier calibrated-ensemble --rubric v3 --provider gemini --model gemini-3.5-flash-lite --sleep 2 --checkpoint runs/benchmark/checkpoint-expanded90-v3.jsonl --out runs/benchmark/proof-expanded90-v3.json

## Multi repo scan

From the original benchmark run, unchanged:

| Repo | Seconds | Fetched | Newest |
| --- | --- | --- | --- |
| openminion/openminion | 3.363 | 25 | 1230 |
| cortensor/community-projects | 2.85 | 25 | 234 |
| Godson-droid/repositter | 1.802 | 0 | None |

A repeat scan during the upgraded run hit GitHub API rate limits; that
failure is recorded in the expanded proof instead of being hidden.

## Rerun

    python scripts/benchmark.py --dataset runs/benchmark/dataset-expanded90.json --frozen-manifest runs/benchmark/dataset-frozen36-manifest.json --classifier calibrated-ensemble --provider gemini --model gemini-3.5-flash-lite --sleep 3 --checkpoint runs/benchmark/checkpoint-expanded90-gemini.jsonl --out runs/benchmark/proof-expanded90.json

## Live classify endpoint

    python scripts/classify_server.py --port 8765
    curl -s localhost:8765/health
    curl -s -X POST localhost:8765/classify -H 'Content-Type: application/json' -d '{"repo":"o/r","number":1,"title":"Crash on save","body":"Saving loses work"}'

Portal Gemma is used when CORTENSOR_API_KEY is set, otherwise Groq with
GROQ_API_KEY. The response carries route, latency, token usage and the
typed report. No key is echoed.

## V4 repo taxonomy profile, preregistered with amendment

V4 learns each repository label taxonomy from maintainer history
disjoint from scored items: closed Docs titled issues, single mapped
category, benchmark and holdout numbers excluded, sampled numbers
recorded in runs/benchmark/proof-v4.json for audit. Preregistration
and amendment: docs/BENCHMARK_V4_PREREGISTRATION.md. The full sample
profile mixed eras (vercel/next.js 29 feature, 70 docs over 100) and
fired zero promotions, published in the proof. Amendment before any
holdout fetch: promotion profile is the most recent 25 labelled rows,
same thresholds, rate at least 0.60, n at least 20, Wilson lower
above 0.50, secondary promoted only on that evidence. Recent profile
vercel/next.js: 24 feature, 1 bug, rate 0.96, Wilson lower 0.8046.
sveltejs/svelte recent profile is 25 docs, rate 1.0. Other profiles
are too small to fire, stated in the proof.

Frozen expanded 90, exploratory after the amendment, v2 predictions
plus promotion layer, no reclassification: accuracy 81.1 percent
(73 of 90) against v2 70.0 percent, feature recall 95.0 percent
(19 of 20) against 45.0 percent, docs recall unchanged 56.7 percent,
docs precision 1.0, bug recall 92.5 percent. Ten promotions fired,
all helped, none hurt. Promotion latency is a cached lookup measured
per row in the proof, no model call.

Fresh holdout, confirmatory, new repositories fastapi/fastapi,
encode/httpx, sveltejs/svelte, vuejs/core (vuejs/core yielded zero
unambiguous labelled rows under the existing label map): 33 closed
issues, labels stripped, profile numbers excluded, v2 ensemble on
Gemini gemini-3.5-flash-lite, errors counted wrong. Base and v4 both
48.5 percent (16 of 33) against 45.5 percent keyword baseline, zero
promotions fired because no holdout row sat on the Docs titled
boundary with qualifying profile evidence. Holdout recall: bug 75.0,
feature 80.0, docs 40.0, question 20.0 percent on support 8, 5, 10,
10. Four rows errored under free tier rate limits and count wrong.
Latency mean 25.739s p50 9.402s p95 93.224s including retry waits,
reported as measured. The holdout shows question and docs are the
remaining weak categories on unseen repositories, and promotion
does not hurt where profile evidence is absent. Amended decision
rule passes: holdout v4 at base, frozen docs recall above 50
percent. Taxonomy promotion is therefore default beside the v2
rubric; v3 stays a published negative.

Rerun v4:

    python scripts/benchmark_v4.py --holdout --per-class 5 --sleep 2

## V5 docs and question intent, preregistered, mixed negative published

V5 was preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before
any v5 profile fetch, holdout fetch or scoring: question intent
signals with explicit change request veto, docs remedy gate,
selective adjudication only on strong intent conflict for latency,
and larger disjoint surface taxonomy profiles (docs surface and
question surface, recent 50 labelled rows each, scanned from up to
1000 recent closed issues per repository, prior scored and profile
numbers excluded, holdout excludes profile numbers). Fresh holdout:
75 closed issues in six repositories never scored before
(pydantic/pydantic, sqlalchemy/sqlalchemy, Textualize/rich,
python/mypy, numpy/numpy, pandas-dev/pandas), support bug 17,
feature 24, docs 13, question 21, labels stripped, Gemini
gemini-3.5-flash-lite, errors counted wrong, checkpoint resume
never reclassified completed rows. Proof:
runs/benchmark/proof-v5.json, dataset and checkpoint beside it.

| Set | Classifier | Accuracy | Keyword baseline |
| --- | --- | --- | --- |
| Fresh holdout 75, v5 base vote | v5 intent rubric | 53.3% (40 of 75) | 41.3% |
| Fresh holdout 75, v5 gated and profile | selective adjudication plus surface profiles | 53.3% (40 of 75) | 41.3% |

| Category | Support | Precision | Recall |
| --- | --- | --- | --- |
| bug | 17 | 0.542 | 0.765 |
| feature | 24 | 0.850 | 0.708 |
| docs | 13 | 0.800 | 0.615 |
| question | 21 | 0.500 | 0.095 |

Docs recall 61.5 percent is up from v4 holdout 40.0 percent and
above frozen 56.7 percent. Question recall 9.5 percent is down
from v4 holdout 20.0 percent: maintainers in these repositories
label symptom stated issues question, and question intent signals
rarely fired on them. Latency mean 5.957s, p50 5.878s, p95 15.71s,
against v4 holdout mean 25.739s and p95 93.224s; selective
adjudication fired on one row. Seventeen rows errored under free
tier 429 and 503 limits across repeated checkpoint resumes and
count wrong, so latency includes zero second error rows; completed
rows alone mean 7.703s and p95 16.308s, still far below v4.
Tokens 39,611 in, 10,302 out, modelled $0.1616 per 1000 at the
same stated rates, free tier.

Profile layer fired zero promotions, published plainly: question
surface profiles were too small to meet thresholds (n 0 to 7 per
repository in the recent scan) and docs surface profiles were bug
dominated (for example pydantic 43 bug of 50, sqlalchemy 44 of
50), because body level docs and example words appear in bug
reports. Larger profiles therefore did not fix question taxonomy.
Decision rule failed on question recall above 20.0 percent, while
accuracy at base, docs recall and latency conditions passed. V5
is therefore a mixed negative result and the prior default, v2
rubric with v4 taxonomy promotion, stands.

Rerun v5:

    python scripts/benchmark_v5.py --per-class 4 --concurrency 3

## V6 symptom stated maintainer question, preregistered, infrastructure blocked negative published

V6 was preregistered in docs/BENCHMARK_V6_PREREGISTRATION.md before
any v6 profile fetch, holdout fetch or scoring, with amendments
recorded in that file before the affected steps: GitHub pagination
caps a single sort scan at 1000 results, so larger history is 1000
recently updated plus 1000 recently created closed issues per
repository deduplicated; the aiohttp slug was corrected to
aio-libs/aiohttp after a 404; provider amendments followed free
tier caps, below. Symptom surface and symptom uncertainty surface
profiles, recent 100 labelled rows each, disjoint from every prior
scored and profile number and from the holdout, chronological scan
order, never label query sampling. Fresh holdout: 56 closed issues
in repositories never scored before (sympy/sympy 9, celery/celery
12, aio-libs/aiohttp 12, redis/redis-py 8,
scikit-learn/scikit-learn 12, matplotlib/matplotlib 3;
urllib3/urllib3 and django/django yielded zero rows under the v6
label map, an enumeration limit stated, not filled by loosening
the map), support bug 15, feature 17, docs 12, question 12, labels
stripped. Proof: runs/benchmark/proof-v6.json, dataset, checkpoint
and profiles beside it.

Profiles learned the label semantic plainly: symptom stated
maintainer history is bug dominated, not question. Celery symptom
uncertainty surface n 51 with 49 bug, scikit-learn n 13 all bug,
aiohttp n 3 all bug, redis n 3 with 1 question; sympy, urllib3
and django profiles n 0 under the label map. Promotions on the current proof net hurt: four fired, one
helped and three promoted question truth to bug on that bug
dominated profile evidence. Symptom gate adjudication fired
once in completed rows. The symptom patterns also missed several
question titles in this holdout, for example TypeError titles and
not honored wording; that is recorded here after the run and was
not tuned on the holdout, because tuning the gate on scored
titles would be gaming.

Infrastructure blocked completion: Gemini, Groq gpt-oss-120b,
Groq gpt-oss-20b and OpenRouter free routes all hit HTTP 429 or
empty content under free tier caps. The current proof, after a
later openrouter/free completion pass, has 33 of 56 rows
completed (17 openrouter/free, 13 Groq 120b, 2 Groq 20b, 1
Gemini, provider per row in the proof) and 23 rows finalized
as error and counted wrong. Base vote 39.3 percent (22 of 56),
gated 39.3 percent, v6 35.7 percent (20 of 56) after promotions
that net hurt, keyword baseline 46.4 percent. Question recall
8.3 percent (1 of 12) against base 33.3 percent, docs recall
66.7 percent, bug recall 46.7 percent, feature recall 23.5
percent, all dominated by the 23 counted errors and not
comparable with v5 Gemini numbers. Latency mean 11.059s and
p95 44.121s include zero second error rows, so they are not a
latency claim. An earlier interim proof read 19.6 percent with
40 errors and is superseded; the current proof is 33 of 56
completed with 23 errors, and the numbers here match it.
Decision
rule failed on accuracy, question recall and bug recall. V6 is
therefore an infrastructure blocked negative result, question
recall 9.5 percent from v5 is not fixed, docs 61.5 percent and
latency improvement from v5 stand as the last completed holdout,
and the prior default, v2 rubric with v4 taxonomy promotion,
stands. Rerunning scripts/benchmark_v6.py when caps reset resumes
error rows only, completed rows never reclassified, and
supersedes this proof.

Rerun v6:

    python scripts/benchmark_v6.py --per-class 3 --concurrency 1 --sleep 4

## V7 repo label semantics, preregistered, question fixed on fresh holdout

Root cause: question is a repository workflow label, not only a
phrasing class. Symptom surface profiles learned bug base rates.
V7 learns conditional label semantics cells over all disjoint
labelled history, proposes secondary question for the held
maintainer proposal, promotes only on repo cell evidence, and
maintainer corrections update the repo cell on approval.
Preregistered in docs/BENCHMARK_V7_PREREGISTRATION.md before any
v7 fetch, with amendments recorded before scoring.

Fresh holdout: 54 closed issues in repositories never scored
before, support bug 6, feature 6, docs 12, question 30, labels
stripped, profile disjoint. Deterministic signal base vote
because model free caps were exhausted; route recorded per row.
Base accuracy 42.6 percent, question recall 26.7 percent.
V7 preregistered: accuracy 42.6 percent, question recall
43.3 percent, secondary question recall 73.3 percent, docs
recall 33.3 percent, bug recall 83.3 percent, 10 promotions.
Decision failed only on docs recall because five docs rows in a
question dominated docs surface cell were promoted to question.
Guard amendment after scoring, exploratory rerun on same
holdout: never promote over docs primary on docs surface.
Guard result accuracy 50.0 percent, question recall 43.3
percent, secondary 73.3 percent, docs recall 66.7 percent,
bug recall 83.3 percent, 6 promotions. Fresh confirmation of
the guard is still required; the preregistered v7 result above
stands and is not replaced.

V6 completion: openrouter/free at 2048 tokens completed rows to
33 of 56, 23 errors remain under caps, question recall 8.3
percent on that proof. Remaining rows need Portal or cap reset;
completed rows are never reclassified.

## V8 fresh confirmation of the v7 docs guard, preregistered, neutral published

The v7 docs guard was exploratory, written after v7 scoring.
V8 tested it on entirely fresh repositories and issues,
disjoint from every prior scored and profile set, preregistered
in docs/BENCHMARK_V8_GUARD_CONFIRMATION_PREREGISTRATION.md
before any v8 fetch. Deterministic v5 signal base vote, the
route the v7 holdout actually used; base, v7 unguarded and
v7 guarded scored on identical rows, the only difference
being the guard. Decision rule fixed in advance: confirmed
only if at least one promotion is blocked, at least one
blocked row has docs truth, and guarded accuracy, docs
recall and question recall are each at or above unguarded.

Attempt 1: eight fresh repositories (eslint, jupyterlab,
webpack, prometheus, docker/compose, ansible,
home-assistant/core, ant-design), 66 rows, support bug 6,
feature 24, docs 18, question 18; webpack, prometheus,
docker/compose and ant-design yielded zero holdout rows
under the fixed label map and profile exclusion, an
enumeration limit stated, not filled. Base, unguarded and
guarded all 42.4 percent (28 of 66) against 27.3 percent
keyword; docs recall 72.2 percent, question recall 16.7
percent, secondary question recall 94.4 percent both ways.
Zero promotions fired and zero were blocked, because no
profile was question heavy: question prior 0 in five
repositories, 0.0108 jupyterlab, 0.0733 docker/compose,
home-assistant profile only 2 labelled rows. Verdict by the
fixed rule: neutral or inconclusive. Proof
runs/benchmark/proof-v8-guard-confirmation.json.

Attempt 2, preregistered in
docs/BENCHMARK_V8_GUARD_REPLICATION_PREREGISTRATION.md after
attempt 1 scored and before any attempt 2 fetch, targeted
repositories where a question workflow plausibly exists,
selection disclosed as not a random sample: biome, bun,
pnpm, flutter, zig, npm/cli, oxc, turborepo. Thirty seven
rows, support bug 1, feature 18, docs 6, question 12;
biome, flutter, oxc and turborepo yielded zero. Base,
unguarded and guarded all 40.5 percent (15 of 37) against
18.9 percent keyword; docs recall 50.0 percent, question
recall 50.0 percent, secondary question recall 91.7 percent
both ways. Again zero promotions and zero blocked: the
highest question prior was zig at 19 of 313, below the 0.15
promotion threshold, and no docs surface cell met the
promotion rule. Verdict: neutral or inconclusive again.
Proof runs/benchmark/proof-v8-guard-confirmation-attempt2.json.

Conclusion stated plainly: across 103 fresh rows in 16
fresh repositories the guard neither helped nor hurt,
because question promotion never fired outside the
question heavy ruff profile where the guard was discovered.
The guard is therefore still unconfirmed on fresh data and
the exploratory v7 guard result, 50.0 percent (27 of 54)
with docs recall 66.7 percent (8 of 12), must be quoted as
exploratory, not confirmatory. No third attempt was run.
The guard stays in the product because it can only block a
promotion over a docs primary on docs surface and it did
not hurt fresh rows, but that is a safety argument, not a
measured fresh benefit.

Rerun v8:

    python scripts/benchmark_v8_guard.py --per-class 6 --attempt 1
    python scripts/benchmark_v8_guard.py --per-class 6 --attempt 2

## V11 two model ensemble, preregistered, infrastructure blocked negative

V11 tested a Gemini plus Groq ensemble with adjudication on
disagreement and the guarded v7 taxonomy layer, preregistered in
docs/BENCHMARK_V11_PREREGISTRATION.md before any v11 fetch.
Fresh holdout: 43 closed issues across cli/cli,
supabase/supabase, huggingface/transformers, getsentry/sentry,
Homebrew/brew and openai/openai-python; grafana/grafana and
apache/airflow yielded zero rows under the fixed label map, an
enumeration limit stated, not filled. Support bug 9, feature
13, docs 12, question 9.

Caps collapsed during the run. Gemini returned HTTP 429 on 37
of 43 rows, Groq HTTP 429 on 15 and HTTP 400 on 16. Routes:
models agree 3, adjudicated 0, one model error 12, both models
error 28. Error rows counted wrong, no deterministic fallback
substituted. Ensemble plus taxonomy accuracy 27.9 percent
(12 of 43), docs recall 33.3 percent, question recall 11.1
percent, secondary question recall 22.2 percent, zero taxonomy
promotions. Deterministic v5 signal on identical rows scored
58.1 percent with docs recall 75.0 and question recall 44.4;
keyword baseline 53.5 percent. Completed rows alone were 12
correct of 15, diagnostic only, not the headline. Decision
rule failed on accuracy against signal, docs, question, bug,
feature and error rate; only accuracy at or above the best
single model passed, because both single models were also cap
blocked. V11 is therefore an infrastructure blocked negative
result, the ensemble docs and question improvement is not
proven, and the prior default stands. Proof
runs/benchmark/proof-v11.json.

Rerun v11:

    python scripts/benchmark_v11.py --per-class 3 --concurrency 2

## V9 learned profile classifier, preregistered, negative published

V9 was preregistered in docs/BENCHMARK_V9_PREREGISTRATION.md
before any v9 fetch or scoring, from aggregate v4 to v8
confusion counts only, with no tuning on scored rows. Diagnosis:
model routes read symptom stated question truth as bug and free
tier caps dominate latency and errors (v4 mean 25.739s p95
93.224s, v5 question recall 9.5 percent with 17 errors, v6 23
errors); the deterministic hand signal base collapses feature
truth to bug (v7 feature recall 16.7 percent, v8 attempts 45.8
and 27.8 percent) while secondary question recall is 73 to 94
percent and primary promotion almost never fires outside ruff.
V9 therefore replaced only the base vote with a multinomial
naive Bayes classifier learned from maintainer labelled profile
history disjoint from the holdout (uniform prior, Laplace alpha
1.0, title tokens twice, title bigrams, document frequency at
least 2), keeping the secondary question proposal and guarded
v7 promotion unchanged. Deterministic route, no model call, so
no cap or retry wait can distort the result. Current guarded
classifier, v9 base and v9 were scored on identical fresh rows
in eight repositories never scored or profiled before (babel,
prettier, vite, tailwindcss, vscode, kubernetes, rails,
laravel), up to 4 per category per repository, labels stripped,
profile numbers excluded and asserted disjoint.

Result, negative: holdout yield was only 20 rows (vite 8,
tailwindcss 4, kubernetes 4, rails 4; babel, prettier, vscode
and laravel zero under the fixed label map and query order, an
enumeration limit stated, not filled), support bug 4, feature
4, docs 12, question 0. Current guarded accuracy 80.0 percent
(16 of 20) on this small docs heavy set, v9 base and v9 both
55.0 percent (11 of 20), keyword baseline 70.0 percent. V9
recall: bug 25.0 percent (1 of 4) against current 100 percent,
feature 50.0 (2 of 4) against 75.0, docs 66.7 (8 of 12)
against 75.0, question not testable with zero support and zero
secondary question recall denominator. Zero promotions fired,
zero error rows. Prediction latency measured per row: mean
0.00021s, max 0.000331s; training 274 rows in 0.774s. Latency
is the one clear gain and it does not rescue accuracy.

Why it failed, stated plainly: chronological profile history
is a skewed training set. Pooled training rows were bug 231,
feature 25, docs 18, question 0 of 274, and 256 of 274 came
from vscode and kubernetes, so learned tokens are mostly two
repositories bug vocabulary and question cannot be predicted
at all. A uniform prior cannot create a missing class or
transfer sparse docs and feature evidence. Decision rule
failed on accuracy at least 5 points above current, feature
recall, question recall and bug recall; only docs recall at
least 40 percent passed. V9 is therefore a negative result,
the prior default stands, and v4 to v8 negatives are preserved
beside it. Any follow up, for example label stratified disjoint
training history or a model route inside a hard deadline with
deterministic fallback recorded per row, needs a new
preregistration and a new fresh holdout; nothing was tuned on
these 20 rows. Proof: runs/benchmark/proof-v9.json, dataset
and profiles beside it.

Rerun v9:

    python scripts/benchmark_v9.py --per-class 4

## V10 docs and question repair, preregistered, mixed published

V10 was preregistered in docs/BENCHMARK_V10_PREREGISTRATION.md
before any v10 fetch, after row level diagnosis of the 157
deterministic v7 plus v8 rows: base accuracy 66 of 157, macro
recall 46.8 percent, 47 rows firing no signal and defaulting
to bug with truth mostly feature and question, docs title
anchoring missing bracketed and mid title docs markers while
uncapped body words inflated docs, feature imperatives absent
from the patterns, and v7 promotion thresholds starving on
sparse minority question labels (zero promotions across 103
fresh v8 rows despite 73.3 to 94.4 percent secondary question
recall). Promoting every secondary proposal was rejected in
the preregistration because retrospectively it collapses bug
and feature recall. V10, in repositter/v10_classifier.py, is
presence capped expanded signals (title pattern weight 3, body
pattern weight 1, each pattern once per field) plus two route
question promotion: explicit uncertainty on a bug base, or at
least one question labelled row in the matching repo label
semantics cell learned from disjoint maintainer history. The
docs guard, explicit change veto and specification assertion
veto are retained. Deterministic, no model call.

Attempt 1: 22 fresh rows, support bug 4, feature 6, docs 12,
question 0; yield storybook 4, mui 4, gradio 0, langchain 6,
angular 8, tensorflow 0, keras 0, streamlit 0, three zero
profile repositories under the fixed label map. V10 accuracy
77.3 percent (17 of 22) against current guarded 59.1 percent
(13 of 22) and keyword 59.1 percent; macro recall 77.8 against
58.3 percent; docs precision 90.0 and recall 75.0 percent
(9 of 12) against current recall 58.3; feature recall 83.3
(5 of 6) against 66.7; bug recall 75.0 (3 of 4) against 50.0;
question not testable, zero support, secondary question recall
undefined; zero promotions, zero errors; prediction latency
mean 0.001s, p95 0.002s as rounded in the proof. Every testable
decision condition passed, but a docs heavy success with no
question rows does not close the question deduction.

Attempt 2 was therefore preregistered in
docs/BENCHMARK_V10_ATTEMPT2_PREREGISTRATION.md before any
attempt 2 fetch, classifier frozen, with holdout label query
pagination to page 3 because profile exclusion eats the first
page, and eight new fresh repositories. Result, negative or
mixed: 34 rows, support bug 8, feature 8, docs 4, question 14;
yield astro 0, nuxt 4, remix 0, trpc 0, TanStack query 14,
chakra 0, react-hook-form 12, vercel 4, five zero or near zero
profile repositories. V10 accuracy 32.4 percent (11 of 34)
against current 29.4 percent (10 of 34) and keyword 35.3
percent; v10 base alone 26.5 percent, so promotion added 2 net
rows. Macro recall 34.4 against 30.8 percent. Docs precision
25.0 and recall 75.0 percent (3 of 4) against current recall
50.0; question precision 50.0 and recall 50.0 percent (7 of
14) against current 35.7; secondary question recall 64.3
percent for v10 against 71.4 current, reported separately and
never counted as primary. Seven promotions fired, 3 helped,
1 hurt, 3 neutral wrong to wrong; route A explicit uncertainty
2, route B repo cell question history 5, all route B in
react-hook-form, the one attempt 2 repository with question
profile history. Feature recall collapsed to 0.0 percent
(0 of 8) against current 25.0, with feature truth promoted to
question 4 times, and bug recall stayed 12.5 percent (1 of 8).
Latency mean 0.002s, p95 0.003s, zero errors. Decision rule
failed on accuracy at least 5 points above current, feature
recall and bug recall; macro, docs and question conditions
passed. No third attempt was run and nothing was tuned on
either attempt.

Combined across both attempts, stated as arithmetic on two
different fresh sets and not a pooled confirmatory claim: v10
28 of 56 against current 23 of 56, docs recall 12 of 16
against 9 of 16, question recall 7 of 14 against 5 of 14,
feature recall 5 of 14 against 6 of 14, bug recall 4 of 12
against 3 of 12. The docs and question gains replicate in
direction; feature and bug do not. V10 is therefore mixed,
attempt 2 negative, and the prior default stands until a
separate decision; v4 to v9 and v11 negatives are preserved
beside it. Proofs: runs/benchmark/proof-v10.json and
runs/benchmark/proof-v10-attempt2.json, datasets and profiles
beside them.

Moat and rival gap, stated plainly: the defensible difference
is not a single label vote, which rivals also have, but the
held secondary proposal, repo label semantics learned from
disjoint maintainer history, promotion only with recorded
evidence and route, and maintainer correction learning on
approval that updates the repo cell without a GitHub write
(unit tested end to end for v10 route B). The measured gap is
that this moat only fires where question history exists in the
profile: route B fired only in react-hook-form, five of seven
attempt 2 promotions, and question profile history was zero in
most fresh repositories in both attempts, so in those
repositories the taxonomy layer is inert and the classifier is
only its signals. Secondary question recall (64.3 to 94.4
percent across v7, v8 and v10 attempt 2) is consistently far
above primary question recall, which is the remaining
unconverted value and the honest rival gap to close, by
correction learning over time rather than by blanket
promotion, which attempt 2 shows eats feature recall.

Rerun v10:

    python scripts/benchmark_v10.py --per-class 4 --attempt 1
    python scripts/benchmark_v10.py --per-class 4 --attempt 2


## V12 fresh repository deterministic holdout, preregistered, negative

V12 was preregistered in `docs/BENCHMARK_V12_PREREGISTRATION.md` before
fetch. Eight repositories not scored or profiled in earlier benchmark
artifacts were fixed in advance: encode/starlette, pallets/click,
python-poetry/poetry, hashicorp/terraform, kubernetes/minikube,
grafana/loki, redis/redis and elastic/elasticsearch. The sampling rule
took at most three closed issues per category per repository using exact
label queries and a frozen label map. No repository was replaced after
seeing yield.

Yield failed before accuracy could carry the claim: only 21 rows were
scored. Terraform yielded 12 balanced rows. Click, Redis and
Elasticsearch yielded three docs rows each. Starlette search returned
422 for every label query, consistent with a renamed repository route,
and Poetry, Minikube and Loki yielded no rows under the exact label map.
That is a label taxonomy and sampling failure, recorded in
`runs/benchmark/fetch-log-v12.json`, not hidden by substitution.

On the 21 scored rows, deterministic signal v5 accuracy was 38.1
percent (8 of 21), below keyword at 42.9 percent (9 of 21) and signal
v2 at 42.9 percent. Bug recall was 66.7 percent, docs recall 41.7
percent, feature recall 33.3 percent, and primary question recall was
0.0 percent on three question rows. Secondary question capture was
66.7 percent, which supports keeping question as a held secondary
proposal rather than trusting the deterministic primary. The
preregistered decision rule failed on row count, question support,
accuracy, keyword lift and question recall. V12 is therefore a negative
result. It does not test the model ensemble or Portal route, and no
threshold was tuned on these rows.

Proof: `runs/benchmark/proof-v12.json`. Dataset:
`runs/benchmark/dataset-holdout-v12.json`. Rerun scoring from the saved
dataset with `.venv/bin/python scripts/benchmark_v12.py`.


## V13 guard confirmation holdout, preregistered, guard confirmed

V13 guard confirmation, preregistered before fetch, ran 160 fresh rows across 16 repositories with no organisation overlap: current v10 with the question intent guard scored 89 of 160 (55.6 percent) against legacy guard off 86 of 160, prior default 83 of 160 and keyword 82 of 160. Question hits held at 11 of 20 while question false positives fell from 22 to 17, paired discordant 3 to 0, so the preregistered decision rule confirms the guard. Absolute accuracy stays modest and feature recall is 41.8 percent, stated plainly.

Sampling followed `docs/BENCHMARK_V13_PREREGISTRATION.md` exactly:
16 primary repositories fixed before fetch, at most five closed issues
per category per repository, every canonical label variant queried
including kind and type prefixed variants and feature request, support
and type support removed from question truth, exactly one mapped
category required, labels stripped before scoring, profile scan
disjoint by issue number, zero yield repositories stated (discourse
and caddyserver yielded no rows under the canonical map). Support
gates passed on primary fetch alone at 160 rows and 20 question rows,
so no reserve repository was fetched. No repository was substituted,
no threshold was tuned, and scoring ran once after dataset freeze.

Arms on identical rows: A current v10 with intent guard on and repo
profile, B legacy v10 guard off, C signal v5 plus secondary proposal
plus v7 promotion with docs guard, D keyword baseline. Per category
recall for A: bug 60.0 percent (33 of 55), feature 41.8 percent
(23 of 55), docs 73.3 percent (22 of 30), question 55.0 percent
(11 of 20). Question false positives fell from 22 in B to 17 in A at
equal question hits. Promotions in A: repo cell question history fired
15 times, helped 4, hurt 7; explicit uncertainty bug surface fired
once, hurt once. In B the explicit uncertainty route fired 6 times and
hurt 4, which is the boilerplate failure the guard removes. Paired
discordant counts are A correct B wrong 3, B correct A wrong 0, and
A correct C wrong 21 against C correct A wrong 15. Wilson intervals
are recorded descriptively in the proof; no significance claim is made.

Decision rule outcome: support gates met, every guard check passed,
guard confirmed against legacy, and adoptable against the prior
default at A minus C equals plus 6 correct. Absolute accuracy remains
modest, feature recall is the weak category, and several repositories
had empty or question free profiles, so the taxonomy layer was inert
there. The guard is confirmed; generalisation is still bounded.

Proof: `runs/benchmark/proof-v13.json`. Dataset:
`runs/benchmark/dataset-holdout-v13.json`. Profiles:
`runs/benchmark/taxonomy-profiles-v13.json`. Fetch log:
`runs/benchmark/fetch-log-v13.json`. Rerun scoring from the saved
dataset with `.venv/bin/python scripts/benchmark_v13.py`.
