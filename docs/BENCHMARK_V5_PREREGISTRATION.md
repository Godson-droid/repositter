# V5 docs and question weak spots, preregistered 17 December 2026

Written before any v5 profile fetch, holdout fetch, or v5 scoring.
V1 to v4 misses were inspected in prior work. The frozen 90 and the
v4 holdout are therefore not untouched tests for v5; the fresh v5
holdout below, in repositories never scored before and disjoint from
every prior scored and profile sampled number, is the confirmatory
test. Publish regardless of outcome.

## Weak spots being fixed

Docs recall 56.7 percent on the frozen 90 and 40.0 percent on the v4
fresh holdout. Question recall 20.0 percent on the v4 holdout, with
question support 10. Holdout latency mean 25.739s and p95 93.224s,
driven by adjudicating weak signal disagreements and free tier retry
waits. V4 taxonomy profiles learned only from Docs titled issues,
recent 25, which cannot speak to question taxonomy and fired zero
promotions on the holdout.

## Hypothesis

Docs and question misses are intent and taxonomy misses, not remedy
misses alone. Maintainers label support seeking and expected
behaviour inquiries as question even when a symptom is described, and
label text remedy surface work as documentation even when capability
words appear. Explicit question intent signals, a docs remedy gate,
and larger disjoint per repository surface taxonomy profiles can
recover those categories without a repository name rule, while
adjudicating only strong intent conflicts cuts latency.

## Label map, fixed in advance

Existing LABEL_TO_CATEGORY plus, for v5 selection and profiles only:
bug v2 and bug v1 to bug, feature request to feature,
issue type: bug report to bug, issue type: documentation and
category: documentation to docs, issue type: enhancement and
issue type: feature request to feature, issue type: question to
question, 00 - bug to bug, 01 - enhancement to feature,
04 - documentation to docs, 33 - question to question,
usage question to question, new feature to feature.
An item counts only when its maintainer labels map to exactly one
category. Labels are stripped before classification.

## Taxonomy profiles, larger and disjoint

For each holdout repository, scan up to 1000 most recently updated
closed issues (10 pages of 100, pull requests excluded). Exclude
every number scored in the frozen 90, the v4 holdout, or sampled in
v4 profiles. From the scan, build two surface profiles from the
most recent 50 labelled rows each, single mapped category only:

- docs surface: title or body excerpt carries documentation, docs,
  example, guide, tutorial, readme, clarify or document signals.
- question surface: title is interrogative, ends with a question
  mark, or carries how, why, is, can, does, what, when, where,
  supported, expected or am I missing intent signals.

Profile fields per surface: n, counts, rate and Wilson 95 percent
lower bound per category, sampled numbers recorded for audit.
Holdout selection excludes every profile sampled number, so profile
and scored sets are disjoint by construction. This doubles the v4
recent window (50 against 25) and adds the question surface v4
lacked. No benchmark label is learned from and no repository name
is hard coded.

## Classifier, fixed in advance

Base vote: one calibrated model call, Gemini gemini-3.5-flash-lite,
v5 rubric. The v5 rubric keeps the v2 capability remedy tree and
adds maintainer intent: question when the reporter seeks an
explanation, usage help, support confirmation or expected behaviour
judgement and requests no change, even if a symptom, error or
limitation is described; docs when the remedy is text, example,
guide or clarification, even if capability words appear; feature
only when a capability change is requested; bug only when promised
behaviour is asserted reproducibly wrong and a code fix is the
remedy.

Deterministic intent signals, versioned v5, title evidence double:
question patterns (interrogative openings, question mark, is X
supported, how do I, why does, can I, am I missing, expected
behaviour, is this intended) and docs patterns (documentation,
example, guide, tutorial, readme, clarify, document). Explicit
change request patterns (feature request, please add, add support,
implement, enhancement) veto the question gate.

Selective adjudication, latency bound: adjudicate with a second
model call only when strong intent conflicts with the base vote:
question intent score at least 3 with no explicit change request
and base vote not question, or docs intent score at least 3 with
no capability signal majority and base vote feature or bug.
Weak disagreements are accepted, unlike v2 to v4. Max tokens 384,
timeout 45 seconds, at most 2 attempts, retry wait 5 seconds,
concurrency 3, no sleep between items. Errors count wrong, no rows
dropped, checkpoint resume never reclassifies completed rows.

Profile promotion after adjudication, deterministic, no model call,
same thresholds as v4 (n at least 20, rate at least 0.60, Wilson
lower above 0.50): docs surface profile promotes docs over feature
or feature over docs on the docs feature boundary; question surface
profile promotes question over bug or feature when question intent
is present, or the dominant bug or feature category over question
when its profile evidence meets thresholds. Promotion is recorded
with profile evidence and whether it helped or hurt.

## Fresh holdout, larger

New repositories never scored before: pydantic/pydantic,
sqlalchemy/sqlalchemy, Textualize/rich, python/mypy, numpy/numpy,
pandas-dev/pandas. Up to 4 closed issues per category per
repository under the v5 label map, single unambiguous maintainer
category, labels stripped, profile and prior numbers excluded.
Target support is therefore up to 24 per category and 96 rows,
against v4 holdout 33 rows with docs and question support 10 each.
Report base vote, gated, and profile promoted metrics side by
side, per category precision and recall, keyword baseline,
promotions helped and hurt, errors, tokens, modelled cost at the
same stated rates, per item latency and wall time.

## Decision rule, fixed in advance

V5 becomes default beside the v2 rubric and v4 promotion only if
all hold on the fresh holdout: v5 accuracy at or above base vote
accuracy, docs recall above 40.0 percent, question recall above
20.0 percent, and mean latency below 25.739s with p95 below
93.224s. Otherwise v5 is published as a negative or mixed result
with the failing condition named, and the prior default stands.
