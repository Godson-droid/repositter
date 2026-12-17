# V6 symptom stated maintainer question, preregistered 17 December 2026

Written before any v6 profile fetch, holdout fetch, or v6 scoring.
V1 to v5 misses were inspected in prior work, so no prior set is an
untouched test for v6. The fresh v6 holdout below, in repositories
never scored before and disjoint from every prior scored and profile
sampled number, is the confirmatory test. Publish regardless.

## Weak spot being fixed

Question recall 9.5 percent (2 of 21) on the v5 fresh holdout, down
from 20.0 percent on v4. Docs recall 61.5 percent and latency mean
5.957s, p95 15.71s improved in v5 and must not be traded away.
Audit of v5 question misses, stated plainly: most are symptom stated
titles, for example a feature not applied correctly, a method failing
for a model shape, a library not supporting a fetch, an install
failure, a type checker failing to infer. Maintainers labelled them
question, usage question or 33 question, often beside duplicate or
expected behavior labels. The v5 question surface required an
interrogative title, so symptom stated question taxonomy was
invisible to it: question surface profiles reached n 0 to 7 per
repository and fired zero promotions.

## Hypothesis

Maintainer question is a label semantic, not only a phrasing. In
many repositories question means: a symptom is stated, but no
promised behaviour violation is asserted with a specification or
reproduction, or the reporter needs a judgement on intended
behaviour, compatibility, installation, support or usage. A
symptom stated surface profile learned from larger disjoint
maintainer history, plus selective adjudication of symptom stated
bug, feature or docs votes carrying uncertainty or support signals
under a question semantics rubric, can recover question recall
without a repository name rule and without gaming the label.

## Label map, fixed in advance

Existing LABEL_TO_CATEGORY_V5 plus, for v6 selection and profiles
only, generic maintainer variants: type: question, kind/question,
triage/question, area/question, support question and type: support
to question; type: bug report to bug; type: feature request and
kind/enhancement to feature; type: documentation request and
kind/documentation to docs. An item counts only when its maintainer
labels map to exactly one category. Labels are stripped before
classification. Co labels such as duplicate, expected behavior,
needs discussion or awaiting info are recorded in the proof as
label semantics evidence, never shown to the classifier and never
used as a feature, because a live unlabelled issue does not carry
them.

## Taxonomy profile, larger history, disjoint

For each holdout repository, scan up to 2000 most recently updated
closed issues (20 pages of 100, pull requests excluded), double the
v5 scan. Exclude every number scored in the frozen 90, the v4
holdout or the v5 holdout, or sampled in v4 or v5 profiles. From
the scan build, from single mapped category rows only:

- symptom surface: title states a symptom (fails, error, does not,
  not working, incompatible, wrong, unexpected, crash, bug prefix,
  cannot, unable, missing, ignored, no effect, throws, broken,
  regression, not applied, not support) and the title is not
  interrogative and carries no explicit change request. Most
  recent 100 labelled rows.
- symptom uncertainty surface: the symptom surface subset whose
  title or body excerpt also carries uncertainty or support signals
  (expected, intended, should, why, how, is this, not sure, maybe,
  seems, appears, help, workaround, am I, question mark in body,
  install or compatibility wording). Most recent 100 labelled rows.

Profile fields per surface: n, counts, rate and Wilson 95 percent
lower bound per category, sampled numbers and maintainer labels
recorded for audit, including how often question rows carried
duplicate or expected behavior co labels. Holdout selection
excludes every profile sampled number, so profile and scored sets
are disjoint by construction. No benchmark label is learned from
and no repository name is hard coded. Sampling is chronological
scan order, never label query sampling, so profile rates are
maintainer base rates on that surface, not inflated by design.

## Classifier, fixed in advance

Base vote: one calibrated model call, Gemini gemini-3.5-flash-lite,
v5 rubric unchanged, so the v6 layer is isolated against the same
base that scored question recall 9.5 percent. Selective
adjudication, latency bound: a second model call with the v6
question semantics rubric only when the base vote is bug, feature
or docs, the item is symptom stated as defined above, uncertainty
or support signal score is at least 2 with title evidence double,
and no explicit change request is present. The v5 intent gate
(question or docs intent score at least 3) also still adjudicates,
with the v6 rubric. Weak disagreements are accepted.

V6 adjudication rubric: question when a symptom is stated but the
reporter asserts no promised behaviour violation against a
specification, supplies no decisive reproduction, or seeks a
judgement on intended behaviour, compatibility, installation,
support or usage, even if the title reads like a bug report and
even if a limitation is described; bug only when promised
behaviour is asserted reproducibly wrong and a code fix is the
remedy; feature only when a capability change is explicitly
requested, a does not support symptom alone is not a request;
docs only when the remedy is text, example or clarification.

Profile promotion after adjudication, deterministic, no model
call, same thresholds as v4 and v5 (n at least 20, rate at least
0.60, Wilson lower above 0.50): symptom uncertainty profile
promotes question over bug, feature or docs on a symptom stated
item, or the dominant bug, feature or docs category over question
when its profile evidence meets thresholds. Promotion is recorded
with profile evidence and whether it helped or hurt. If no profile
meets thresholds, zero promotions is published plainly.

Latency and errors, fixed in advance: max tokens 384, timeout 45
seconds, at most 2 attempts per call, retry wait 5 seconds,
concurrency 2, no sleep between items. Error rows may be retried
in at most 3 passes over error rows only; completed rows are never
reclassified. Final errors count wrong, no rows dropped. This
bounds the free tier 429 and 503 error inflation that counted 17
rows wrong in v5, and the pass count is recorded in the proof.

## Fresh holdout

New repositories never scored before: sympy/sympy, celery/celery,
aiohttp/aiohttp, urllib3/urllib3, redis/redis-py,
scikit-learn/scikit-learn, matplotlib/matplotlib, django/django.
Up to 3 closed issues per category per repository under the v6
label map, single unambiguous maintainer category, labels
stripped, profile and prior numbers excluded. Target support is
therefore up to 24 per category and 96 rows. A repository yielding
zero rows in a category under the label map is stated as an
enumeration limit, not filled by loosening the map after the fact.
Report base vote, gated, and profile promoted metrics side by
side, per category precision and recall, keyword baseline,
promotions helped and hurt, errors, tokens, modelled cost at the
same stated rates, per item latency and wall time.

## Decision rule, fixed in advance

V6 becomes default beside the v2 rubric and v4 promotion only if
all hold on the fresh holdout: v6 accuracy at or above base vote
accuracy, question recall above 20.0 percent (the bar v5 failed)
and above the v5 9.5 percent, docs recall above 40.0 percent so
the v5 docs gain is not traded away, bug recall at or above 50.0
percent so symptom adjudication does not hollow out bug, and mean
latency below 25.739s with p95 below 93.224s, the v4 holdout
latency v5 improved on. Otherwise v6 is published as a negative
or mixed result with the failing condition named, and the prior
default stands.

## Amendment, 17 December 2026, before holdout fetch or scoring

The first profile scan hit a platform limit: the GitHub issues
endpoint returns 422 beyond the first 1000 results, so page 11 of
a single updated sort scan is unreachable. No v6 holdout row had
been fetched and nothing had been scored when this was found, and
the incomplete profile was not saved. Amendment: the larger
history scan is up to 1000 most recently updated closed issues
plus up to 1000 most recently created closed issues, deduplicated
by number, same surfaces, same recent 100 caps, same thresholds,
same decision rule. Scanned count in the proof is rows actually
read across both sorts.

Second amendment, same day, before holdout fetch or scoring: the
preregistered slug aiohttp/aiohttp returned 404 on profile scan;
the repository is aio-libs/aiohttp. Slug corrected, nothing else
changed. Profiles already scanned for sympy/sympy and
celery/celery stand as fetched.

Third amendment, same day, before any completed holdout row:
Gemini gemini-3.5-flash-lite returned HTTP 429 on every classify
attempt and the checkpoint held zero completed rows. Provider
amended to Groq openai/gpt-oss-120b for base vote and adjudicator
alike, so base against v6 isolation holds inside the holdout.
Cross version comparison against v5 Gemini numbers carries a
provider caveat, stated in the results. Rubric, gate, thresholds,
holdout, error passes and decision rule unchanged.
Correction to the third amendment: the checkpoint held one
completed Gemini row (celery/celery 3437, docs), not zero. It is
retained under the never reclassify completed rows rule and
disclosed as a mixed provider row in the results; every other
completed row is Groq.
Fourth amendment, same day: Groq openai/gpt-oss-120b also hit
HTTP 429 caps mid holdout, 42 of 56 rows still error after pass 1
and pass 2 errored throughout. Remaining error rows only are
amended to Groq openai/gpt-oss-20b, base vote and adjudicator
alike within each remaining row. Completed rows are never
reclassified. Provider mix per row is recorded in the proof and
disclosed in the results; cross version comparison carries that
caveat. Error passes restart for the amended provider and the
total is disclosed.
Fifth amendment, same day: free tier tokens per minute caps kept
erroring at concurrency 2 with no sleep. Remaining error rows
run at concurrency 1 with 20 seconds sleep between items. Per
row latency remains classify duration; sleep is in wall time
only and disclosed. Completed rows never reclassified.
Sixth amendment, same day: Groq daily caps exhausted on both
models. Remaining error rows only are amended to OpenRouter
z-ai/glm-5.3:free, base vote and adjudicator alike within each
remaining row, concurrency 1 with 4 seconds sleep for the free
tier 20 requests per minute cap. Completed rows never
reclassified. Provider mix disclosed in proof and results.
Seventh amendment, same day: Gemini, Groq both models and
OpenRouter free routes all returned HTTP 429 or empty content
under free tier caps, with 16 of 56 holdout rows completed.
Proof is finalized from checkpoint with remaining rows counted
error and wrong, publish regardless. Rerunning the script when
caps reset resumes error rows only and supersedes this proof;
completed rows are never reclassified.

Eighth amendment, same day, before completing remaining rows:
OpenRouter free router openrouter/free answered with a 2048 token
budget where 384 token reasoning models returned empty content.
Remaining error rows only run on openrouter/free, base vote and
adjudicator alike within each row, max tokens 2048, concurrency 1.
Completed rows are never reclassified. Provider and token budget
mix is recorded per row and disclosed; latency includes the larger
budget and is not claimed as a latency improvement.
Completion timeout amended to 120 seconds, one attempt, because
the free router reasoning route exceeded 45 seconds; errors still
count wrong and completed rows are never reclassified.
