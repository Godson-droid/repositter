# V10 attempt 2, preregistered 18 December 2026

Written after v10 attempt 1 scored and before any attempt 2
profile fetch, holdout fetch or scoring. Both attempts are
published in local docs and proof regardless of outcome.
Attempt 1 is not replaced, hidden or rerun. No publish to any
live surface is authorised by this document.

## Why a second attempt exists

Attempt 1, preregistered in
docs/BENCHMARK_V10_PREREGISTRATION.md, ran 22 fresh rows in
eight fresh repositories. By its fixed decision rule it passed
every testable condition: v10 accuracy 77.3 percent (17 of 22)
against current guarded 59.1 percent (13 of 22), macro recall
77.8 against 58.3 percent, docs recall 75.0 percent (9 of 12)
against 58.3, feature recall 83.3 percent (5 of 6) against
66.7, bug recall 75.0 percent (3 of 4) against 50.0. But the
holdout was enumeration limited and docs heavy: support bug 4,
feature 6, docs 12, question 0, so question recall, the
category v10 promotion exists to repair, was not testable, and
zero promotions fired. Yield was storybook 4, mui 4, gradio 0,
langchain 6, angular 8, tensorflow 0, keras 0, streamlit 0;
three repositories had zero profile rows under the fixed label
map. A success with no question rows does not close the
question deduction, exactly as the v8 guard neutral result did
not close the guard deduction. Attempt 1 therefore stands as a
small docs heavy positive, not as question evidence.

Two structural enumeration causes are fixed here, before any
attempt 2 fetch, with the classifier itself frozen. First,
profile exclusion eats the first holdout page: the profile scan
samples the most recent closed issues, and the holdout label
query in updated order returns largely the same recent issues,
which are then excluded, so a single 50 row page can yield
zero even where labelled history is plentiful (gradio profile
176 rows, holdout 0). Attempt 2 pages each label query up to
page 3 at 50 per page, stopping when the category quota fills.
Pagination changes enumeration depth only; label map, queries,
quota, exclusions, classifier, promotion routes and decision
rule are unchanged. Second, attempt 2 repositories are fixed
below from general knowledge of generic label conventions,
chosen before any fetch; selection is disclosed as not a
random sample. No repository is added, removed or swapped
after fetch, whatever the yield.

## Fresh repositories, fixed in advance

withastro/astro, nuxt/nuxt, remix-run/remix, trpc/trpc,
TanStack/query, chakra-ui/chakra-ui,
react-hook-form/react-hook-form, vercel/vercel.

None appears in any prior benchmark proof, dataset, profile or
preregistration, including v9 and v10 attempt 1, checked
locally before this document was written. The runner asserts
this structurally before fetching.

## Method and decision rule

Identical to attempt 1 in every other respect: same profile
scan, label map, label queries, up to 4 per category per
repository, labels stripped, profile and holdout disjoint and
asserted, current and v10 base and v10 scored on identical
rows, promotions recorded with route and helped or hurt,
secondary question recall reported separately, exact docs and
question precision and recall, measured prediction latency,
errors counted wrong, no row dropped, zero yield stated as an
enumeration limit.

The attempt 1 decision rule applies unchanged. In addition,
attempt 2 is reported as question evidence only if question
support is at least 4; below that, question remains not
testable and is stated as such however the other conditions
score. If attempt 2 fails any testable condition, v10 is
published as mixed with attempt 1 positive and attempt 2
negative beside each other, and no third attempt is run in
this closure. Nothing is tuned on attempt 1 or attempt 2 rows.
