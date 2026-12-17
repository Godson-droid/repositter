# Portal quorum vote: execution plan

Status: code ready, vote not yet recorded. The recorded quorum run in
runs/quorum-chat/proof.json has Gemini and Groq votes only, because no
CORTENSOR_API_KEY was present in that environment. That limit is stated
in the proof, the dashboard and the video. This plan closes it with a
real Portal Gemma vote. Nothing here simulates a vote.

## What is ready

scripts/portal_quorum_proof.py runs the same four recorded items
through Portal Gemma, Gemini and Groq concurrently and writes
runs/quorum-chat/proof-portal.json with every vote, failure, latency
and completion id, dissent preserved. Without CORTENSOR_API_KEY in the
environment it refuses with exit code 2 and writes nothing. A test
pins that refusal. The key is read from the environment only, never
printed and never stored in the proof, repo or chat.

## The only missing input

A Portal API key in the environment of the machine running the script.
Portal keys were created in the Portal playground on 16 December 2026
and deliberately never stored. Two honest routes, in order:

Route A, browser held key, preferred. A browser task signs in to
Cortensor Portal with Continue with Google on the held session, opens
the playground, creates a fresh key named RepoSitterQuorum, and in the
same browser session runs the four item classify calls against the
Portal API with model gemma4 and max_tokens 512, recording per item
status, latency, completion id and returned category. The key never
leaves the browser session and is revoked after the run. Gemini and
Groq votes for the same four items are rerun locally in the same hour
so the three router table is one recorded run, with the Portal leg
labelled browser executed and its timestamps shown. Concurrency claim
stays exact: Gemini and Groq concurrent locally, Portal leg timed in
browser, not claimed as same process concurrency.

Route B, environment key. If a key is ever injected into this
environment through the secure credential flow, run
CORTENSOR_API_KEY set python scripts/portal_quorum_proof.py and the
proof is same process concurrent across all three routers. Do not
paste a key into chat, a file or a commit to make this route happen.

## After the run, update every surface

Proof file first, then docs/QUORUM_CHAT.md recorded run table,
README, JUDGE.md, DEMO.md, demo/buidl-submission.md, dashboard quorum
panel, community PR files and body, Dora About, and a new video cut
only if narration claims change. State answered count exactly, for
example Portal answered 4 of 4, or fewer with the failure shapes kept.
If Portal capacity fails on the day, record the 429 or 503 shapes as
finding F22 evidence and retry once later; never fill the gap with a
replay labelled live.
