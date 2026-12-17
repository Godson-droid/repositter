# V7 repo label semantics and correction learning, preregistered 17 December 2026

Written before any v7 profile fetch, holdout fetch or scoring.
Prior misses were inspected, so prior sets are not untouched.
The fresh holdout below is confirmatory. Publish regardless.

## Root cause

Question recall failed at 9.5 percent in v5 and the v6 symptom
surface was bug dominated. The error is treating question as a
phrasing class. Maintainer question is a repository workflow
label: some repositories route symptom reports with no asserted
specification violation to question or support, others label the
same surface bug. A symptom only surface therefore learns bug
base rates and cannot recover question. The classifier also
forced one label, so a correct secondary question proposal was
invisible in primary recall and maintainer correction did not
update the repository profile.

## Fix, fixed in advance

1. Repo label semantics profile from disjoint closed labelled
history, all surfaces, not symptom only. For each repository,
scan up to 1000 updated plus 1000 created closed issues,
excluding every prior scored or profile sampled number and the
holdout. Single mapped category rows only. Conditional cells:
interrogative, symptom uncertainty, symptom specification
assertion, limitation, explicit change, docs surface. Each cell
records n, counts, rates, Wilson lower bounds and sampled
numbers. Overall category prior and question co labels are
recorded for audit, never shown as item features.
2. Secondary question proposal: when primary is bug, feature or
docs, no explicit change request is present, no specification
violation is asserted, and uncertainty or interrogative evidence
is present, secondary category is question for the held
maintainer proposal. Secondary recall is reported separately
and never counted as primary accuracy.
3. Primary promotion only on repo evidence: secondary question
promotes when the matching conditional cell has n at least 12,
question rate at least 0.35, and question is the plurality or
within 0.10 of plurality, or when overall question prior is at
least 0.15 with matching cell question rate at least 0.30.
These lower thresholds than v4 are preregistered because
question is a minority workflow label; a 0.60 majority rule
structurally cannot fire. Promotion is recorded with cell
evidence. Specification assertion or explicit change request
vetoes promotion.
4. Maintainer correction learning: a correction record carries
repo, surface cell, from and to category. Applying an approved
correction increments that repo cell count for the corrected
category and decrements no history; it is held at the approval
gate in chat and never writes to GitHub. Future promotion uses
the updated cell. Correction learning is unit tested and shown
in chat, not used to tune the holdout.
5. Classifier base vote uses the completed v6 route where
available; deterministic repo semantics layer is provider
independent so provider caps cannot erase the taxonomy result.
Base, secondary, promoted and keyword metrics are reported.

## Fresh holdout

Repositories never scored before: astral-sh/ruff,
facebook/react, pytorch/pytorch, rust-lang/rust, golang/go,
nodejs/node, denoland/deno, microsoft/TypeScript. Up to 3 per
category per repository under an expanded generic label map
fixed in code before fetch, single unambiguous category,
labels stripped, profile and prior numbers excluded. Zero
yield is an enumeration limit, not filled by loosening after
fetch.

## Decision rule

V7 succeeds only if question primary recall above 20 percent,
accuracy at or above base, docs recall above 40 percent, bug
recall at or above 50 percent, and secondary question recall
above primary question recall. Otherwise publish negative or
mixed with failing condition named. No repository name rule,
no holdout label learning, no gate tuning on holdout titles.

Amendment before any successful v7 fetch: core GitHub API rate
limit exhausted and authenticated credential stale. Profile and
holdout fetch use GitHub search issues endpoint with the same
repository, closed, label and chronological sort semantics,
same exclusions and caps. No v7 row had been fetched or scored.
Scan size amended before successful fetch to up to 200 updated
plus 200 created closed issues per repository under search rate
limits; preregistration said up to 1000 plus 1000.

Holdout size amended before any v7 scoring to up to 6 per category per repository because label yield at 3 was too low; same repos map exclusions.

Guard amendment after v7 scoring, exploratory only: promotions
hurt five docs rows in a question dominated docs surface cell.
Product guard: never promote question over a docs primary on
docs surface; secondary question remains a held proposal only
outside docs surface. Rerun on same holdout is exploratory and
does not replace the preregistered v7 result; fresh confirmation
is required before claiming the guard as confirmatory.
