# Cortensor builder workflow, reusable parts and maintainer pilot

RepoSitter has two external user runs recorded on 19 Dec 2026, by Pax and Samuel. Pax,
an outside user, ran the hosted demo with no sign in and no writes,
classified five openminion issues in 5.7 to 6.3 seconds each, and ran
quorum and closed loop calls, all seven Gemini carried after the
5 second hedge with Portal not achieved in those calls. Full record:
docs/EXTERNAL_USER_RUN_2026_12_19.md. Samuel, the second external user, made seven live submissions on 19 Dec 2026, all Gemini carried: five classify submissions (issues 1295, 1294, 1293, 1292 and 1290) all returned bug in about six seconds each; issue 1290 rerun with wait for Portal completion returned bug in 80.782 seconds, Portal completion not achieved; and closed loop issue 1295 returned consensus bug in 15.918 seconds, Gemini vote counted and Portal vote not counted. Earlier landed Portal completion records remain separate dated records and are not his result. Full record: docs/EXTERNAL_USER_RUN_2_2026_12_19.md. Pricing is proposed and
untested. No revenue, waitlist or maintainer pilot scorecard result
is claimed, and Alex Chernysh is not counted as a user. This document
states the builder workflow it proves, the parts another Cortensor
builder can reuse, and the exact pilot that could create maintainer
scorecard evidence.

## The builder workflow

A Cortensor builder shipping an agent into a real repository queue faces
five recurring problems:

| Builder problem | RepoSitter pattern | Evidence |
| --- | --- | --- |
| The agent repeats work every run | Persistent memory diff before classification | Cross run skip artifacts and store read back |
| A model route fails or returns empty content | Portal token floor, bounded retry, fallback with attribution | F21, F22, Portal attempt ledger |
| Providers disagree | Quorum with dissent, failed votes, deadline and grace preserved | Quorum proof and hosted route |
| The agent could write publicly by mistake | Dangerous tool held by policy, approval resume, read back | Approval artifacts and one approved real write in the current 19 Dec proof, separate from the historical November scratch label proof |
| Success is claimed without effect | Tool call and store effect verification | F16 and F20 artifacts, record proof |

The relevance claim is therefore not only issue triage. RepoSitter is a
worked example of memory, Portal routing, subagents, typed outputs,
policy confirmation and diagnostics composing into one accountable agent
workflow.

## Reusable components

- `repositter/portal.py`: Portal Gemma classify adapter with the 512
  token reasoning floor, empty reasoning retry, capacity retry honouring
  Retry-After, attempt timing and request identifiers.
- `repositter/endpoint.py`: hosted classify hedge, Portal completion
  mode, one in flight Portal queue, attempt ledger, quorum grace,
  rate limits, concurrency queue and secret scrubbing.
- `repositter/quorum.py`: concurrent router voting with dissent and
  deadline failure preservation.
- `repositter/taxonomy.py`: repository label semantics, secondary
  category proposals and maintainer correction learning.
- `repositter/proxy_env.py`: preserving NO_PROXY normalization for the
  bracketed IPv6 failure in F1.
- `scripts/verify_evidence.py`: offline headline claim verification.
- `scripts/benchmark_v12.py`: preregistered fresh repository holdout
  harness with prior repository contamination check.
- `docs/FINDINGS_CONFIRMATION_MATRIX.md`: status separation pattern for
  confirmed, filed, self reported and historical findings.

## Fifteen minute maintainer pilot

The pilot needs no payment, no account with the author and no GitHub
write.

1. Clone the repository and run `scripts/verify_all.py`.
2. Run five read only items from the maintainer repository with
   `--no-propose`.
3. The maintainer marks category, priority and suggested labels right
   or wrong under their own taxonomy.
4. The maintainer answers three trust questions: whether approval
   gating is the right model, which label the rubric missed, and what
   would make the tool unsafe or useless in their queue.

### Pilot scorecard

Record only what the maintainer actually supplied:

| Field | Record |
| --- | --- |
| Repository | Name only with maintainer permission |
| Items reviewed | Count |
| Category agreement | Correct count and denominator |
| Priority agreement | Correct count and denominator |
| Label agreement | Correct count and denominator |
| Missing taxonomy labels | Exact labels named |
| Approval gate verdict | Keep, change or remove, with reason |
| Pricing response | Exact response to the proposed price |
| Permission to quote | Yes or no |

Until one maintainer completes this scorecard, maintainer pilot
users remain zero. The Pax and Samuel external user runs are recorded separately and are not a pilot scorecard. A clone, star, page view or compliment
is not a pilot user, and Alex Chernysh is not counted as a user.

## Pricing test, not pricing proof

Proposed hosted pricing remains $9 per repository per month and $29 per
team per month for up to five repositories. The pilot pricing test is a
direct question after the maintainer sees their own five reports:

> If this ran on your repository with memory between runs, approval
> gated writes and read back verification, would $9 per repository per
> month be obviously cheap, about right, or too much? What evidence
> would change that answer?

Record the exact answer. Do not convert politeness into willingness to
pay. A paid pilot, signed order or payment is the first pricing proof.

## Outreach drafts awaiting approval

Nothing below has been sent. Each draft needs Godson approval for the
named recipient and exact text before use.

### Maintainer pilot draft

> I built RepoSitter, an OpenMinion and Cortensor Portal triage agent
> that remembers prior triage, preserves provider dissent, and holds
> every GitHub write behind human approval. Two external user runs (Pax and Samuel, both 19 Dec 2026) are recorded, and I am looking for one maintainer to run five read only
> items from their own queue and mark the reports right or wrong under
> their taxonomy. No GitHub write happens in the pilot. Would you be
> willing to spend fifteen minutes on that scorecard?

### Cortensor builder draft

> RepoSitter is a worked OpenMinion pattern for accountable queue
> agents: persistent memory diff, Portal Gemma configured first server side with Gemini hosted hedge fallback, a genuine hosted Portal completion landed 19 Dec 2026 with
> fallback attribution, quorum dissent, approval gated writes and
> effect verification. The findings matrix separates one confirmed
> merged fix from filed and self reported items. I would value a
> builder review of which reusable part is most useful and which claim
> still reads weakest.

### Pricing interview draft

> I am testing whether approval gated repository triage has a real
> buyer before building billing. The proposed price is $9 per
> repository per month, untested, with two external user runs (Pax and Samuel) recorded. After
> seeing five reports on your own queue, would that price be obviously
> cheap, about right, or too much, and what proof would you need before
> paying it?
