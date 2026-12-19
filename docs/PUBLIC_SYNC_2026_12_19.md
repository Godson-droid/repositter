# Public sync copy for RepoSitter closure sprint

Prepared 2026-12-19 for DoraHacks BUIDL 51339 and community PR 224.
Godson approved publishing verified fixes across repo, dashboards, Dora
and PR 224. This file is the exact sync source. Update the test count
and v12 benchmark line from the final verified local run before using
it. Do not add maintainer confirmation, hosted Portal success, users or
revenue without new external evidence.

## Closure state

RepoSitter is a maintainer triage agent built on OpenMinion 0.1.27 and
Cortensor Portal Gemma. It diffs a GitHub queue against persistent
memory, classifies new items into typed reports, preserves provider
dissent, and holds every GitHub write behind explicit human approval
with read back verification.

Evidence: 643 collected tests, offline evidence verifier 28/28, live
probes 108/108, nine visuals, hosted dashboard live, and one approved
real write landed on 19 Dec 2026 on scratch issue 1. Findings remain
22 numbered findings: 1 maintainer confirmed with merged fix, 4 filed
upstream, 15 self reported with local artifacts, and 2 historical.

Honest limits: no hosted Portal completion is claimed, findings
confirmation depth trails the strongest rival builds, fresh holdout
generalisation and question recall are weak, external users are zero,
and pricing is proposed and untested.

## How it works

Scan separates new queue items from items already triaged in persistent
memory. Classify sends new items to Portal Gemma first when configured,
with bounded fallback and typed report validation. Record writes memory
and verifies the effect by store read back, so silent no op success is
caught. Propose holds a suggested GitHub label write in the SDK policy
flow; approval resumes the same thread, executes once, and reads the
result back.

## Portal, quorum and chat

Portal Gemma is primary and Gemini is the configured hosted fallback.
Default classify hedges Gemini in after 5 seconds inside a 90 second
ceiling. Portal completion mode delays that hedge to 65 seconds so a
genuine Portal verdict can finish, queues Portal classify one at a
time, honours Retry-After on capacity retry, and records queue wait,
timing, status, request identifier and completion identifier in the
attempt ledger. A fallback win is never relabelled as Portal success.

Quorum votes concurrently under a 90 second ceiling with a 15 second
grace after the first answered vote. Dissent, failed votes and pending
votes are preserved; pending votes are not success or dissent.
Maintainer chat is grounded, can classify through quorum, records
corrections, and can never execute a GitHub write.

## Findings

F9 is maintainer confirmed with merged fix PR 815. Issues 1230, 1275,
1280 and 1281 are filed upstream without maintainer confirmation of the
remaining claims. Fifteen findings are self reported with local
artifacts and two are historical. The confirmation matrix separates
those states so no reader has to take the count on trust.

## Benchmarks and negatives

Frozen set and fresh holdout evidence are different and are not quoted
interchangeably. V2 reached 70.0 percent on the frozen expanded 90.
V4 taxonomy reached 81.1 percent on that frozen set after amendment,
while its fresh holdout was 48.5 percent. Later fresh holdouts and
negative versions remain published, including weak question recall.
The v12 fresh repository deterministic holdout was preregistered before
fetch and failed its decision rule: 21 rows yielded, signal accuracy
38.1 percent against 42.9 percent keyword, primary question recall
0.0 percent and secondary capture 66.7 percent. It is published as a
negative result and does not test the model ensemble or Portal route.

## Pricing, grace and labels

Proposed pricing is $9 per repository per month and $29 per team per
month for up to five repositories. It is untested, external users are
zero, and no revenue is claimed. Quorum grace is 15 seconds after the
first answered vote inside a 90 second ceiling. Dated hosted classify
calls remain separate: 9.965 seconds on 18 Dec 2026, 5.68 second
classify and 15.933 second quorum on 19 Dec 2026, with Portal hedged
out in those calls.

## Links

- Hosted demo: https://repositter-classify.onrender.com
- Dashboard: https://godson-droid.github.io/repositter/
- Repository: https://github.com/Godson-droid/repositter
- Demo video: https://youtu.be/-1R9VBXWsZA
- Judge guide: https://github.com/Godson-droid/repositter/blob/main/JUDGE.md
- Findings: https://github.com/Godson-droid/repositter/blob/main/FINDINGS.md
