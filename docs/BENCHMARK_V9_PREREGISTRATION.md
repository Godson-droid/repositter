# V9 learned profile classifier, preregistered 18 December 2026

Written before any v9 profile fetch, holdout fetch or scoring.
Publish the result in local docs and proof regardless of outcome.
No publish to any live surface is authorised by this document.
Prior scored rows were inspected only as aggregate confusion
counts for the diagnosis below; no v9 parameter, token, threshold
or repository choice was tuned on any scored row, title or body.

## Diagnosis of v4 to v8, aggregate only

Model routes: v4 holdout 48.5 percent (16 of 33), docs recall
40.0, question recall 20.0, latency mean 25.739s p95 93.224s.
V5 holdout 53.3 percent (40 of 75), docs recall 61.5, question
recall 9.5 (question truth went to bug 9, error 6, of 21),
latency mean 5.957s p95 15.71s with 17 error rows counted wrong
at zero seconds. V6 is infrastructure blocked: 23 of 56 rows
error, accuracy 35.7 percent on the current proof, question
recall 8.3, feature recall 23.5, latency mean 11.059s p95
44.121s distorted by zero second error rows. Symptom stated
question truth is read as bug by model and symptom profiles
alike, and free tier caps plus retry waits dominate latency
and error counts, so a model route cannot currently be the
measured improvement.

Deterministic route: v7 guarded exploratory 50.0 percent
(27 of 54), feature recall 16.7 (feature truth to bug 5 of 6),
docs recall 66.7, question recall 43.3, secondary question
recall 73.3. V8 attempt 1: 42.4 percent (28 of 66), feature
recall 45.8, docs 72.2, question 16.7, secondary question
94.4, zero promotions. V8 attempt 2: 40.5 percent (15 of 37),
feature recall 27.8 (feature truth to bug 9 of 18), docs 50.0,
question 50.0, secondary question 91.7, zero promotions.
Three structural causes follow. First, the hand signal base
has narrow bug patterns and defaults to bug when no signal
fires, so feature truth collapses to bug and bug precision is
very low (0.0625 and 0.0714 in v8). Second, generic body words
such as example and guide inflate docs, so question truth
leaks to docs and bug. Third, secondary question detection
works (73 to 94 percent) but primary promotion almost never
fires outside the question heavy ruff profile, so the held
proposal does not become primary recall. The bottleneck is
the primary base classifier, not the secondary layer and not
the docs guard, which v8 left unconfirmed and neutral.

## Fix, fixed in advance

V9 replaces only the deterministic hand signal base vote with
a multinomial naive Bayes classifier learned from maintainer
labelled history that is disjoint from the holdout, then keeps
the existing secondary question proposal and guarded v7
promotion layer unchanged. Learned token evidence is the
standard remedy for narrow hand patterns: feature, docs and
question wording is learned from each field of repositories
instead of enumerated by hand, and prediction is deterministic
and millisecond scale, so no model cap, retry wait or error
row can distort latency or accuracy. Route is recorded per row
as deterministic learned profile classifier; no model call is
made and no model accuracy or latency claim is made from v9.

Classifier, all parameters fixed here before fetch:
training rows are the single mapped category rows from the
same chronological profile scan as v7 and v8 (up to 200
recently updated plus 200 recently created closed issues per
repository through the GitHub search endpoint), pooled across
the fresh repositories. Holdout numbers exclude every profile
sampled number, asserted in the runner. Features are lowercase
alphanumeric tokens of length at least 3 from title and the
1200 character body excerpt, title tokens counted twice (the
existing title double weight convention), plus title bigrams,
minus a fixed English function word list in the runner that
keeps interrogatives. Vocabulary is tokens and bigrams with
training document frequency at least 2. Laplace smoothing
alpha 1.0. Uniform class prior, because the holdout is
stratified up to a fixed number per category per repository
and the chronological profile prior is bug dominated; the
uniform prior matches the evaluation design and is not fitted
to any scored row. Prediction is maximum log posterior with
fixed tie break order bug, feature, docs, question. A category
with zero pooled training rows cannot be predicted and that
fact is recorded if it occurs. No repository name feature, no
maintainer label feature, no holdout label learning.

Three classifiers are scored on identical fresh rows: current
(v5 signal base plus guarded v7 promotion), v9 base (naive
Bayes alone) and v9 (naive Bayes plus the same guarded
promotion). Keyword baseline, secondary question recall,
promotions with helped or hurt, per category support,
precision and recall, confusion counts, training and profile
counts, repository yield and measured per row prediction
latency are reported for all. Errors are counted wrong and no
row is dropped; the deterministic route is expected to have
zero error rows, and any exception row is recorded as error.

## Fresh holdout, fixed in advance

Repositories never scored or profiled before: babel/babel,
prettier/prettier, vitejs/vite, tailwindlabs/tailwindcss,
microsoft/vscode, kubernetes/kubernetes, rails/rails,
laravel/framework. The runner asserts none of these slugs
was a scored or profile repository in prior benchmark
artifacts, checked structurally over repo fields, repo lists
and profile keys plus prior preregistration docs; a slug
mentioned inside an issue body is not a scored repository.
Amendment recorded before any v9 fetch: the first freshness
check matched body mentions of microsoft/vscode in prior
proofs, so the check was made structural as described, with
repositories, method and decision rule unchanged. Fresh repositories
make issue overlap with prior scored and profile sets
impossible by construction.

Holdout selection: closed issues only, single unambiguous
maintainer category under the existing v7 label map, labels
stripped before classification, up to 4 per category per
repository, chronological updated order. Label queries per
category are tried in this fixed generic order, stopping when
the category quota fills, at most three labels per category:
bug, kind/bug, type: bug; enhancement, feature,
kind/enhancement; documentation, docs, kind/documentation;
question, type: question, kind/question. Zero or low yield is
an enumeration limit and is not filled by loosening the map,
adding repositories or raising quotas after fetch. Search
calls are paced for the unauthenticated search rate limit and
a 403 is retried after a wait; pacing is recorded, not hidden.

## Decision rule, fixed in advance

V9 succeeds only if all of these hold on the fresh holdout:
v9 accuracy is at least 5 percentage points above current
guarded accuracy on identical rows; v9 feature recall is at
or above current feature recall; v9 docs recall is at least
40 percent; v9 question recall is above 20 percent and at or
above current question recall; v9 bug recall is at least 50
percent where bug support is at least 4, otherwise that
condition is recorded as not testable and does not pass or
fail the run. Secondary question recall is reported and never
counted as primary accuracy.

If any testable condition fails, v9 is published as a negative
or mixed result with the failing condition named, the prior
default stands, and v4 to v8 negatives are preserved beside
it, not replaced. If all pass, v9 is still only a fresh
holdout result on these repositories with a deterministic
learned base; it does not retroactively confirm the v7 docs
guard, does not replace model route numbers, and promotion to
product default needs a separate decision. No gate, token,
alpha, prior or threshold tuning on the holdout is permitted
after scoring; any follow up needs a new preregistration and
a new fresh holdout.
