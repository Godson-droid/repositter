# V8 guard replication attempt 2, preregistered 18 December 2026

Written after attempt 1 scored and before any attempt 2
profile fetch, holdout fetch or scoring. Both attempts are
published in local docs and proof regardless of outcome.
Attempt 1 is not replaced, hidden or rerun.

## Why a second attempt exists

Attempt 1, preregistered in
docs/BENCHMARK_V8_GUARD_CONFIRMATION_PREREGISTRATION.md, ran
66 fresh rows in eight fresh repositories. Verdict by its own
fixed rule: neutral or inconclusive. Zero promotions fired
under either classifier and zero promotions were blocked,
because no attempt 1 profile was question heavy: question
prior was 0 in five repositories, 0.0108 in jupyterlab,
0.0733 in docker/compose, and home-assistant/core profile
had only 2 labelled rows. Base, unguarded and guarded all
scored 42.4 percent (28 of 66). A guard that never fires
cannot be confirmed or refuted, so attempt 1 neither closes
nor fails the deduction.

The v7 exploratory guard only ever fired in astral-sh/ruff,
the one v7 repository with a question workflow prior above
0.15. Testing the guard therefore requires repositories
where a question workflow plausibly exists. Attempt 2
repositories are fixed below on that stated criterion,
chosen from general knowledge of their label conventions,
not from any fetch, profile or score in this run. This
selection is disclosed because it is not a random sample:
attempt 2 estimates the guard effect where question
promotion can fire, not its average effect everywhere.
Attempt 1 remains the estimate where it cannot fire.

## Fresh repositories, fixed in advance

biomejs/biome, oven-sh/bun, pnpm/pnpm, flutter/flutter,
ziglang/zig, npm/cli, oxc-project/oxc, vercel/turborepo.

None appears in any prior benchmark proof, dataset, profile
or preregistration, including attempt 1, checked locally
before this document was written. No repository is added,
removed or swapped after fetch, whatever the yield.

## Method and decision rule

Identical to attempt 1 in every other respect: same label
map, label queries, profile scan, holdout selection, up to
6 per category per repository, labels stripped, profile and
holdout disjoint, deterministic v5 signal base vote, base
and v7 unguarded and v7 guarded scored on identical rows,
only difference is the docs guard, every promotion and
blocked promotion recorded with truth, no row dropped, zero
yield stated as an enumeration limit.

The guard is confirmed only if the attempt 1 rule holds on
attempt 2: at least one blocked promotion, at least one
blocked docs truth row, guarded accuracy, docs recall and
question recall each at or above unguarded. If attempt 2 is
again neutral, the guard stays unconfirmed and no third
attempt is run in this closure. If any guarded metric falls
below unguarded, the guard fails fresh confirmation. Either
way attempt 1 neutral result is reported beside attempt 2.
