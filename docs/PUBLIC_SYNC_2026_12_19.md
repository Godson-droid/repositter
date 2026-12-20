# Public sync copy for RepoSitter closure sprint

Prepared 2026-12-19 for DoraHacks BUIDL 51339 and community PR 224.
This file is the exact sync source for the closure sprint. Do not add
maintainer confirmation, hosted Portal success, users or revenue
without new external evidence.

## Closure state

RepoSitter is a maintainer triage agent built on OpenMinion 0.1.27 and
Cortensor Portal Gemma. It diffs a GitHub queue against persistent
memory, classifies new items into typed reports, preserves provider
dissent, and holds every GitHub write behind explicit human approval
with read back verification.

Evidence: 653 collected tests passing, offline evidence verifier 28/28, live
probes 108/108, nine visuals, hosted dashboard live, and one approved
real write landed on 19 Dec 2026 on scratch issue 1. Findings remain
22 numbered findings: F9 is the maintainer confirmed finding through
merged fix PR 815; 5 filed upstream including F16 as issue 1304, 14 self
reported with local artifacts, and 2 historical. F1 is a duplicate of
existing issue 1157 and is not confirmed.

Honest limits: A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false. Portal timings together: fast dated calls were 9.965 second classify smoke on 18 Dec 2026 and 5.68 second classify plus 15.933 second quorum on 19 Dec 2026, carried by Gemini. Earlier Portal completion wait attempts on 19 Dec 2026 were three classify Gemini hedged wins around 65.7 to 66.3 seconds with Portal not achieved, and a Portal wait quorum request (999f2ba96db24967) returned Gemini single consensus with Portal grace exceeded after 70.848 seconds, completion_id null, Portal not counted. Those were earlier attempts; a genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false. Findings confirmation depth trails the strongest rival builds, fresh holdout
generalisation and question recall are weak, two external user runs are
recorded (Pax and Samuel, 19 Dec 2026, no sign in, no writes, five openminion
issues classified in 5.7 to 6.3 seconds each plus quorum and closed
loop calls, all seven Gemini carried after the 5 second hedge with
Portal not achieved in those calls; docs/EXTERNAL_USER_RUN_2026_12_19.md),
pricing is proposed and untested, no revenue is claimed, and Alex
Chernysh is not counted as a user.

## How it works

Scan separates new queue items from items already triaged in persistent
memory. Classify sends new items to Portal Gemma first when configured,
with bounded fallback and typed report validation. Record writes memory
and verifies the effect by store read back, so silent no op success is
caught. Propose holds a suggested GitHub label write in the SDK policy
flow; approval resumes the same thread, executes once, and reads the
result back.

## Portal, quorum and chat

Portal Gemma is configured first server side and Gemini is the configured hosted fallback. Groq is not hosted and OpenRouter code is not configured.
Default classify hedges Gemini in after 5 seconds inside a 90 second
ceiling. Portal completion mode delays that hedge to 80 seconds and starts Portal at 768 tokens so a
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

F9 is maintainer confirmed with merged fix PR 815. Filed upstream mapping: invented tool mechanism component of compound F19 issue 1230, F2 issue 1275, F7 issue 1280, F4 and F8 issue 1281, and F16 issue 1304 only, without maintainer confirmation of the remaining claims. Fourteen findings are self reported with local
artifacts and two are historical. Findings arithmetic: 1 confirmed (F9) + 5 filed findings (F2, F4, F7, F8 and F16) + 14 self reported (including compound F19) + 2 historical = 22. The five filed findings sit across four issues because F4 and F8 share issue 1281; a fifth filed issue, 1230, covers only the invented tool mechanism component of compound F19, so five filed issues touch six finding labels without double counting F19. The confirmation matrix separates
those states so no reader has to take the count on trust.

## Benchmarks and negatives

Frozen set and fresh holdout evidence are different and are not quoted
interchangeably. V2 reached 70.0 percent on the frozen expanded 90.
V4 taxonomy reached 81.1 percent on that frozen set after amendment,
while its fresh holdout was 48.5 percent. Later fresh holdouts and
negative versions remain published, including weak question recall.
V13 guard confirmation, preregistered before fetch, ran 160 fresh rows across 16 repositories with no organisation overlap: current v10 with the question intent guard scored 89 of 160 (55.6 percent) against legacy guard off 86 of 160, prior default 83 of 160 and keyword 82 of 160. Question hits held at 11 of 20 while question false positives fell from 22 to 17, paired discordant 3 to 0, so the preregistered decision rule confirms the guard. Absolute accuracy stays modest and feature recall is 41.8 percent, stated plainly.

The v12 fresh repository deterministic holdout was preregistered before
fetch and failed its decision rule: 21 rows yielded, signal accuracy
38.1 percent against 42.9 percent keyword, primary question recall
0.0 percent and secondary capture 66.7 percent. It is published as a
negative result and does not test the model ensemble or Portal route.

## Pricing, grace and labels

Proposed pricing is $9 per repository per month and $29 per team per
month for up to five repositories. It is untested, two external users
run is recorded, and no revenue is claimed. Quorum grace is 15 seconds after the
first answered vote inside a 90 second ceiling. Dated hosted classify
calls and Portal completion wait attempts are stated together in the
honest limits paragraph above. Relay audit window: 624 chat completions
averaging 17.96 seconds in the full committed relay log, 15 Nov 2026 to
18 Dec 2026 UTC, failures preserved.

## Links

- Hosted demo: https://repositter-classify.onrender.com
- Dashboard: https://godson-droid.github.io/repositter/
- Repository: https://github.com/Godson-droid/repositter
- Demo video: https://youtu.be/sZb9w1C5e04
- Judge guide: https://github.com/Godson-droid/repositter/blob/main/JUDGE.md
- Findings: https://github.com/Godson-droid/repositter/blob/main/FINDINGS.md

## Dora sidebar links to add

Existing sidebar already links video, repo, dashboard, issue 805,
PR 815, PR 224, issue 1230 and hosted demo. Add if the editor allows:
- Issue 1275: https://github.com/openminion/openminion/issues/1275
- Issue 1280: https://github.com/openminion/openminion/issues/1280
- Issue 1281: https://github.com/openminion/openminion/issues/1281
- Issue 1304: https://github.com/openminion/openminion/issues/1304
If sidebar slots do not allow all four, link all five filed issues in
the body: 1230, 1275, 1280, 1281 and 1304. Reupload
docs/assets/dashboard-mobile.png into the unuploaded image slot.

Tonight update 19 Dec 2026: two fix pull requests are submitted separately, PR 1282 for issue 1275 and PR 1305 for issue 1304. Counted Portal quorum vote landed, request 2c141e3a7e234115, Portal docs vote counted in 64.888 seconds, completion chatcmpl-946, Gemini HTTP 503, single agreement not unanimous. Installable package repositter 0.2.0 is available from the repository with a five minute quickstart in docs/PACKAGE_QUICKSTART.md. Tests are 653 collected tests passing from 372 test functions. Two external user runs by Pax and Samuel remain recorded, pricing untested.
