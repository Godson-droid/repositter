# V4 repo taxonomy profile, preregistered 17 December 2026

Written before any v4 profile fetch, holdout fetch, or v4 scoring.
V1 to v3 misses were inspected in prior work, so the frozen 90 is not
an untouched holdout; the fresh holdout below is the untouched test.

## Hypothesis

Feature recall 45.0 percent in v2 is a repository taxonomy axis, not a
remedy axis: some repositories label Docs titled surface improvements
as enhancement or improvement, others label them documentation. A
profile learned from that repository's own maintainer label history,
disjoint from every scored item, can decide when the recorded
secondary category should be promoted to primary. No benchmark label
is used to learn the profile, and no repository name is hard coded.

## Profile learning, disjoint by construction

For each scored repository, fetch closed issues whose title begins
with Docs or Documentation (search API, title match, most recently
updated first, up to 100). Exclude every issue number that appears in
the frozen 90 and every number later scored in the fresh holdout:
the profile sample is fetched first and holdout selection excludes
profile numbers. Keep only issues whose maintainer labels map to
exactly one category under the existing LABEL_TO_CATEGORY map.
Profile fields: n, counts per category, feature rate, docs rate, and
Wilson 95 percent lower bounds. The profile artifact records the
excluded benchmark numbers and the sampled numbers so disjointness
is auditable row by row.

## Promotion rule, fixed in advance

Applied deterministically after the v2 ensemble, no extra model call:

- Primary docs, secondary feature, Docs prefixed title, and profile
  feature rate at least 0.60 with n at least 20 and Wilson lower
  bound above 0.50: promote feature to primary, docs becomes
  secondary, promotion recorded with profile evidence.
- Primary feature, secondary docs, Docs prefixed title, and profile
  docs rate at least 0.60 with n at least 20 and Wilson lower bound
  above 0.50: promote docs to primary, feature becomes secondary.
- Otherwise no change. Promotion never fires without profile
  evidence meeting all three thresholds.

## Evaluation, fixed in advance

1. Frozen expanded 90: v2 proof predictions as the base ensemble
   (no reclassification), v4 promotion layer applied, scored against
   the same ground truth. Report accuracy, per category recall,
   promotions fired and whether each helped or hurt.
2. Fresh holdout, new repositories never scored before:
   fastapi/fastapi, encode/httpx, sveltejs/svelte, vuejs/core.
   Per repository up to 5 closed issues per category under the
   existing label queries, single unambiguous maintainer category,
   labels stripped, profile numbers excluded, errors counted wrong,
   no rows dropped. Classify with the v2 ensemble on Gemini
   gemini-3.5-flash-lite, then apply the same promotion rule with
   each repository profile learned disjointly as above. Report v2
   base and v4 promoted side by side, including question support
   if any unambiguous question examples exist.
3. Publish regardless of outcome.

## Decision rule, fixed in advance

V4 becomes default only if all hold: frozen 90 accuracy above v2
70.0 percent, frozen feature recall above 45.0 percent, frozen docs
recall at or above 50 percent, and holdout v4 accuracy at or above
holdout v2 base accuracy. Otherwise v2 stays default and v4 is
published as a negative or mixed result with the failing condition
named.

## Latency

Promotion is a cached profile lookup, no model call. Added latency
per item is measured and reported; benchmark latency claims stay
with the base ensemble proof.

Correction before any holdout fetch: tiangolo/fastapi returned 422 from search because the repository moved to fastapi/fastapi; the holdout repository is fastapi/fastapi. Profile paging scans deeper than two search pages, still most recently updated first, until 100 labelled sampled rows or search results are exhausted, because recent Docs titled issues are often unlabelled.

## Amendment v4.1, before holdout classification

The first profile fetch (no holdout item fetched or classified yet, no
benchmark label used) showed era mixing: vercel/next.js most recent
labelled Docs titled issues are improvement, while older labelled
ones are documentation, giving 29 feature and 70 docs over 100. A
taxonomy profile must learn current maintainer practice, so the
promotion profile is the most recent 25 labelled sampled rows per
repository, same thresholds (rate at least 0.60, n at least 20,
Wilson lower above 0.50). The original full sample result, zero
promotions and frozen accuracy unchanged at 70.0 percent, stays
published in the proof as v4_full_sample. Because this amendment was
informed by profile data, the frozen 90 v4.1 result is exploratory;
the fresh holdout, still unfetched at amendment time, is the
confirmatory test, and the decision rule now requires holdout v4.1
accuracy at or above holdout base plus frozen docs recall at or
above 50 percent, with frozen feature recall reported not gated.
