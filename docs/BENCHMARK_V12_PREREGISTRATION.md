# Benchmark v12 preregistration: fresh repository deterministic holdout

Registered 2026-12-19 before fetching or scoring any v12 row.

## Question

Does the current deterministic maintainer intent signal generalise to
repositories that were not scored or profiled in any earlier RepoSitter
benchmark artifact, especially for maintainer labelled questions?

This is not a model ensemble claim and not a Portal claim. It tests the
deterministic signal used for demo mode, intent gates and secondary
proposals. A weak result must be published beside the earlier holdouts.

## Fresh repositories

The repositories below were selected before fetch and checked against
the repository slugs recorded in earlier benchmark proof and dataset
artifacts:

- `encode/starlette`
- `pallets/click`
- `python-poetry/poetry`
- `hashicorp/terraform`
- `kubernetes/minikube`
- `grafana/loki`
- `redis/redis`
- `elastic/elasticsearch`

The script fails before fetch if any selected slug appears as a scored
or profile repository in an earlier benchmark artifact. A mere mention
inside an issue body does not count as scored or profiled.

## Sampling rule

For each repository and each category, fetch closed issues through the
GitHub search API using these exact label queries in order:

- bug: `bug`
- feature: `enhancement`, then `feature`
- docs: `documentation`, then `docs`
- question: `question`

Take at most three issues per category per repository, newest updated
first. Exclude pull requests, duplicates, and any issue whose full label
set maps to more than one category under the frozen v12 label map in
`scripts/benchmark_v12.py`. Strip maintainer labels before scoring.
Record every fetch status and the yield by repository and category. Do
not replace a low yield repository after seeing results.

## Classifiers scored on identical rows

1. Current deterministic signal v5 primary category.
2. Current deterministic signal v5 plus secondary question proposal.
   Secondary capture is reported separately and never counted as
   primary accuracy.
3. Deterministic signal v2 primary category, as a prior signal control.
4. Keyword baseline.

No model call, profile learning, repository specific rule or threshold
change is allowed in v12.

## Decision rule fixed before fetch

V12 is a positive generalisation result only if every condition holds:

- at least 64 scored rows;
- question support at least 12 rows;
- signal v5 primary accuracy at least 55 percent;
- signal v5 accuracy at least 10 percentage points above keyword;
- question recall at least 30 percent;
- docs recall at least 40 percent;
- bug recall at least 50 percent.

If any condition fails, v12 is published as a negative or mixed result,
the prior default stands, and no threshold is tuned on v12 rows. A
future version needs a new preregistration and new fresh repositories.

## Artifacts

- Dataset: `runs/benchmark/dataset-holdout-v12.json`
- Proof: `runs/benchmark/proof-v12.json`
- Script: `scripts/benchmark_v12.py`
