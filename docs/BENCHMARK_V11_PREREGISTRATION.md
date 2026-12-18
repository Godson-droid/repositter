# V11 model ensemble docs and question repair, preregistered 18 December 2026

Written before any v11 profile fetch, holdout fetch or scoring.
Publish the result in local docs and proof regardless of outcome.
No live surface publish is authorised by this document.

## Diagnosis

Docs and question remain the weak categories. V5 model holdout:
docs recall 61.5 percent, question recall 9.5 percent. V7
deterministic fresh holdout: docs 66.7 with exploratory guard,
question 43.3, secondary question 73.3. V8 fresh guard test:
docs 72.2 then 50.0, question 16.7 then 50.0, guard neutral.
Single model and deterministic routes each miss a different
slice: symptom stated maintainer question is read as bug, docs
remedy is read as feature, and generic body words inflate docs.
A cap probe on 18 December 2026, before this preregistration,
showed Gemini gemini-3.5-flash-lite and Groq
openai/gpt-oss-120b both answering a classify call, while
OpenRouter free returned no JSON. The probe used a synthetic
item, not holdout data.

## Fix, fixed in advance

V11 is a two model ensemble with deterministic evidence and a
taxonomy layer, labels stripped, no repository name rule.

1. Gemini and Groq each classify independently with the v5
calibrated maintainer intent rubric, temperature 0, max tokens
384, timeout 45 seconds, at most 2 attempts, retry wait 5
seconds. Votes run concurrently; wall latency is measured.
2. Deterministic v5 signal category and scores are recorded.
If both models agree, that is the ensemble vote. If they
disagree, a Gemini adjudication call with the v5 adjudication
rubric receives both votes and signal scores as context and
decides from the issue. If one model errors, the other model
vote is the ensemble vote and the error is recorded. If both
error, predicted is error and counted wrong. No deterministic
fallback is substituted for a failed model ensemble.
3. The guarded v7 taxonomy layer then applies unchanged:
secondary question proposal and repo label semantics promotion
learned from disjoint profile history, docs guard on. Ensemble
alone and ensemble plus taxonomy are both scored, so the layer
cannot hide a model result.
4. Comparators on identical rows: Gemini alone, Groq alone,
deterministic v5 signal, keyword baseline. Secondary question
recall is reported separately and never counted as primary
accuracy. Every vote, error, token count and latency is in the
proof rows. Checkpoint resume never reclassifies a completed
row; error rows are final for this run and counted wrong.

## Fresh holdout, fixed in advance

Repositories never scored or profiled before, disjoint from
v9 and v10 lists: cli/cli, grafana/grafana, supabase/supabase,
huggingface/transformers, apache/airflow, getsentry/sentry,
Homebrew/brew, openai/openai-python. The runner asserts none
of these slugs was a scored or profile repository in prior
benchmark artifacts, checked structurally over repo fields,
repo lists and profile keys plus prior preregistration docs;
a slug mentioned inside an issue body is not a scored
repository. Amendment recorded before any v11 fetch: the first
freshness check matched body mentions of apache/airflow and
supabase/supabase in prior proofs, so the check was made
structural as described, with repositories, method and
decision rule unchanged.

Profile and holdout fetch reuse the v7 method unchanged:
chronological profile scan up to 200 recently updated plus 200
recently created closed issues per repository, single mapped
category rows, holdout closed issues only, single unambiguous
maintainer category, labels stripped, up to 3 per category per
repository, profile sampled numbers excluded and asserted
disjoint. Zero or low yield is an enumeration limit, not filled
by loosening the label map or adding repositories after fetch.

## Decision rule, fixed in advance

V11 succeeds only if all testable conditions hold for ensemble
plus taxonomy on the fresh holdout: accuracy at least 5
percentage points above deterministic v5 signal accuracy;
accuracy at or above the better single model accuracy; docs
recall at least 60 percent where docs support is at least 4;
question recall at least 40 percent where question support is
at least 4; bug and feature recall each at least 50 percent
where support is at least 4; error rows at most 10 percent of
holdout. A category with support below 4 is recorded not
testable and neither passes nor fails the run.

If any testable condition fails, v11 is published as a
negative or mixed result with the failing condition named and
the prior default stands. No prompt, gate or threshold tuning
on the holdout is permitted after scoring.
