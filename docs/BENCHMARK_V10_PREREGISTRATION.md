# V10 docs and question signal and promotion repair, preregistered 18 December 2026

Written before any v10 profile fetch, holdout fetch or scoring.
Publish the result in local docs and proof regardless of outcome.
No publish to any live surface is authorised by this document.
Prior v7 and v8 rows were inspected for diagnosis and the v10
design was compared retrospectively on those rows; that
retrospective comparison is exploratory, is reported below, and
is not a confirmatory claim. The fresh holdout below is the
confirmatory test. No tuning on the v10 holdout is permitted.

## Diagnosis of docs and question failures, v4 to v8

V4 fresh holdout: 48.5 percent, docs recall 40.0, question
recall 20.0. V5 fresh holdout: docs recall 61.5, question
recall 9.5 (2 of 21); symptom stated maintainer question was
read as bug. V7 fresh holdout: question recall 43.3 (13 of 30),
secondary question recall 73.3, docs recall 33.3 unguarded and
66.7 with the exploratory docs guard. V8 guard confirmation:
103 fresh rows in 16 fresh repositories, guard neutral and
unconfirmed, zero promotions fired and zero blocked in both
attempts, because no profile met the v7 promotion thresholds
(cell n at least 12, question rate at least 0.35, or repo
question prior at least 0.15 with cell rate at least 0.30).

Row level diagnosis on the 157 deterministic v7 plus v8 rows,
base vote being the v5 signal category: accuracy 66 of 157,
macro recall 46.8 percent, recall bug 7 of 13, feature 17 of
48, docs 25 of 36, question 17 of 60. Four structural causes.

First, zero signal collapse: 47 of 157 rows fire no v5 signal
at all and default to bug; their truth is feature 20, question
18, bug 5, docs 4. The default bucket is mostly not bug, which
is why bug precision is 0.0625 and 0.0714 in v8.

Second, docs title anchoring: the v5 docs pattern requires a
title starting with docs or a body word such as documentation,
example or guide. Bracketed or prefixed docs markers, docs
mentioned mid title, and example improvement titles fire
nothing, while repeated generic body words inflate docs on
question and bug rows because body occurrences are counted
without a cap. Docs misses are 11 of 36, question truth leaks
to docs 14 of 60.

Third, feature imperative blindness: feature truth goes to bug
20 of 48. Imperative capability titles (support, make, keep,
preserve, expose, upgrade, new rule, tracking) are absent from
the v5 feature patterns, so they fall into the zero signal bug
default.

Fourth, promotion threshold starvation: secondary question
detection works (73.3 to 94.4 percent secondary recall) but
primary promotion almost never fires outside the question
heavy ruff profile. Question is a sparse minority workflow
label in chronological profile scans, so a 0.35 cell rate with
n at least 12, or a 0.15 repo prior, structurally cannot fire
in most repositories. Promoting every secondary proposal is
not the fix: retrospectively it lifts accuracy on these
question oversampled holdouts but collapses bug recall to 3 of
13 and feature recall to 10 of 48, which would hurt at natural
label frequencies. Promotion needs independent evidence, not
a lower blanket threshold.

## Fix, fixed in advance

V10 is a deterministic classifier in
repositter/v10_classifier.py. No model call, no repository
name rule, no maintainer label feature, labels stripped.

1. Presence capped expanded signals. Each pattern counts at
most once in the title (weight 3) and once in the body excerpt
(weight 1), so repeated template body words cannot outvote a
title. Pattern sets are generic: docs markers anywhere in the
title including bracketed and prefixed forms, documentation,
readme, example, guide, tutorial, clarify, typo; feature
imperatives at title start (add, support, allow, enable,
implement, introduce, expose, make, keep, preserve, upgrade,
update, change, provide, offer) plus feature request, rfe,
new rule or option or feature or api, tracking issue, option,
ability to, deprecate; bug markers including bracketed bug,
crash, regression, traceback, exception, not working, broken,
fail, error, does not, ignored, wrong, unexpected, typeerror,
valueerror; question interrogative title, trailing question
mark, how do or to or can, is it possible, can i, why does or
is or do, am i missing, expected behaviour, is this intended
or expected or normal, any way or idea or help, question
prefix. Highest score wins, fixed tie order docs, feature,
bug, question as in the existing signal scorer, zero signal
defaults to bug and is recorded as zero signal.

2. Two route question promotion. The existing secondary
question proposal (uncertainty or interrogative evidence, no
explicit change request, no specification assertion, docs
guard: never over a docs primary on docs surface) promotes to
primary question only with independent evidence from either
route: route A, the v10 base is bug and explicit uncertainty
is present (interrogative title, or is this intended or
expected or normal, am i missing, is it possible, any way or
idea, how do or to or can i, why does or is or do, expected
behaviour, not sure if or whether or how, should this or it
work or be, is this or it supported, workaround), because a
symptom stated bug surface with explicit uncertainty is the
maintainer question semantics v6 and v7 identified, while a
docs or feature primary already carries remedy evidence and is
not overridden on phrasing alone; or route B, the matching
repo label semantics cell, learned from disjoint maintainer
history exactly as in v7, contains at least one question
labelled row, because any question history in the matching
surface cell is repository taxonomy evidence that the v7
thresholds starved. Every promotion records its route, cell,
cell n, cell counts and question rate. Secondary question
recall is reported separately and never counted as primary
accuracy.

Retrospective exploratory comparison on the inspected 157 v7
plus v8 rows, stated so the fresh result can be judged against
it and not mistaken for confirmation: v10 would score 87 of
157 (55.4 percent) against base 66 of 157 (42.0 percent),
macro recall 56.5 against 46.8 percent, recall bug 7 of 13,
feature 24 of 48, docs 26 of 36, question 30 of 60. Expected
fresh gain if even half of that replicates: accuracy at least
5 points above current, question recall up, docs recall flat
or up, no bug or feature collapse. If the fresh holdout does
not show it, v10 is a negative result and the prior default
stands.

## Fresh holdout, fixed in advance

Repositories never scored or profiled before, and disjoint
from the parallel v9 repository list: storybookjs/storybook,
mui/material-ui, gradio-app/gradio, langchain-ai/langchain,
angular/angular, tensorflow/tensorflow, keras-team/keras,
streamlit/streamlit. The runner asserts none of these slugs
occurs in prior benchmark artifacts, excluding v10 artifacts,
this preregistration and docs/BENCHMARK.md. Fresh repositories
make issue overlap with prior scored and profile sets
impossible by construction.

Profile: same chronological scan as v7 and v8, up to 200
recently updated plus 200 recently created closed issues per
repository through the GitHub search endpoint, single mapped
category rows only, cells and priors built by the existing
build_semantics_profile. Holdout: closed issues only, single
unambiguous maintainer category under the v7 label map plus
the generic labels in the fixed queries below, labels stripped
before classification, up to 4 per category per repository,
profile sampled numbers excluded and asserted disjoint. Label
queries per category in fixed order, stopping when the quota
fills, at most three per category: bug, kind/bug, type: bug;
enhancement, feature, kind/enhancement; documentation, docs,
kind/documentation; question, type: question, kind/question.
Zero or low yield is an enumeration limit, not filled by
loosening the map, adding repositories or raising quotas after
fetch. Search calls are paced and a 403 is retried after a
wait; pacing and any error row are recorded, errors count
wrong, no row is dropped.

Three classifiers are scored on identical fresh rows: current
(v5 signal base plus guarded v7 promotion), v10 base (v10
signals alone) and v10 (v10 signals plus two route promotion).
Keyword baseline, secondary question recall, promotions with
route and helped or hurt, per category support, precision and
recall, macro recall, confusion counts, profile counts,
repository yield and measured prediction latency are reported
for all.

## Decision rule, fixed in advance

V10 succeeds only if all of these hold on the fresh holdout:
v10 accuracy is at least 5 percentage points above current
guarded accuracy on identical rows; v10 macro recall is above
current macro recall; v10 docs recall is at least 40 percent
and at or above current docs recall minus 10 points; v10
question recall is above 20 percent and at or above current
question recall; v10 feature recall is at or above current
feature recall; v10 bug recall is at least 50 percent where
bug support is at least 4, otherwise recorded as not testable.
Conditions on a category with zero support are recorded as not
testable and neither pass nor fail the run.

If any testable condition fails, v10 is published as a
negative or mixed result with the failing condition named, the
prior default stands, and v4 to v8 results are preserved
beside it, not replaced. If all pass, v10 is still only a
fresh holdout result with a deterministic base; it does not
retroactively confirm the v7 docs guard, does not replace
model route numbers, and promotion to product default needs a
separate decision. No pattern, gate or threshold tuning on the
holdout is permitted after scoring; any follow up needs a new
preregistration and a new fresh holdout.
