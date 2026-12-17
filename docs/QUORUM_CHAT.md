# Multi router quorum and maintainer chat

Two rival strengths closed in RepoSitter terms: Quorum style multi
router voting, and a Camit style conversational maintainer surface.
Both are grounded in RepoSitter proof, not generic chat.

## Quorum classify

`repositter/quorum.py` classifies one item independently and
concurrently through up to three routers: Portal Gemma, Gemini
gemini-3.5-flash-lite and Groq openai/gpt-oss-120b. Every vote is
kept with model, category, priority, latency in seconds, completion
id and token usage. Dissent is preserved in the result, never
averaged away. A failed router never fails the quorum while at least
one router answered. Consensus is the majority category; agreement is
stated as unanimous, majority, tie broken or single. A tie is broken
by router precedence Portal, then Gemini, then Groq, and the result
says tie broken instead of pretending consensus. Confidence is the
winning share of answered routers.

Portal joins only when CORTENSOR_API_KEY is set in the environment.
Its absence is recorded, not simulated. No key is echoed in any
result or proof.

Endpoint: `POST /quorum` beside `POST /classify`, served by
`scripts/classify_server.py`. Proof runner:
`scripts/quorum_chat_proof.py`, writing `runs/quorum-chat/proof.json`.

## Recorded live run

Four sample items, Gemini and Groq voting concurrently, no Portal key
present in that environment:

| Item | Consensus | Agreement | Gemini | Groq |
| --- | --- | --- | --- | --- |
| Crash on startup with traceback | bug | single | HTTP 503 in 2.573s | bug in 3.310s |
| Docs: how to enable polling | docs | unanimous | docs in 7.313s | docs in 2.207s |
| Add support for webhook retries | feature | unanimous | feature in 2.047s | feature in 2.527s |
| Polling confusing and incompatible | docs | unanimous | docs in 2.180s | docs in 4.618s |

The Gemini 503 on item 1 is the F21 capacity lesson across providers:
the quorum still answered, and the failure stayed in the proof.

## Maintainer chat

`repositter/chat.py`, endpoint `POST /chat`. A maintainer asks in
plain words and gets grounded answers: classify a pasted issue
through the quorum, why a verdict won with every vote and dissent,
benchmark facts, findings and upstream status, approval gate rules,
classify routes, and what RepoSitter remembers. Every reply names
its grounding. Chat can never approve or execute a GitHub write; it
explains what is held and what approval would do.

Chat memory is multi turn and grounded in the conversation itself:
compare every verdict so far, summarise counts by category with
dissent, corrections and notes, reference the first or previous
verdict, the docs one, or where a named router dissented, ask who
dissented, ask what label is held, record a maintainer correction
that replaces the consensus in conversation and at the held proposal,
and leave notes the chat can recall. Corrections and notes travel in
conversation history, never to GitHub: chat still cannot approve or
execute a write.

The dashboard carries a recorded quorum panel and chat demo with the
same four items and grounded answers. It replays recorded proof, it
does not call a model from the browser and no key is exposed.

## Tests

87 tests passing, including quorum majority with dissent preserved,
unanimous and single agreement, tie broken by precedence and stated,
router failure tolerated, all routers failing raises, concurrent
latency, chat grounded intents, chat explaining dissent, chat
classify through the quorum, multi turn compare, summary, verdict
references, correction and note memory, the Portal quorum proof
refusal without a key, and the recorded proof shape.

## Gap closure update (2026-12-17)

- 87 tests; benchmark 70.0% on the 90-issue benchmark (feature recall 45%); evidence verifier 18 checks.
- Chat depth: compare view and correction notes added to the quorum chat flow (see `docs/QUORUM_CHAT.md`).
- Portal quorum Route A (Cortensor Portal playground, model `gemma4`, `max_tokens` 512, key `RepoSitterQuorum` created for this run and revoked immediately after; secret never published):

| Item | Portal label | Confidence | HTTP | Completion | Latency | Tokens |
|---|---|---:|---:|---|---:|---:|
| Crash on startup with traceback | bug | 0.98 | 200 | chatcmpl-572 | 47341 ms | 502 |
| Docs: how to enable polling | docs | 0.98 | 200 | chatcmpl-500 | 64292 ms | 455 |
| Add support for webhook retries | feature | 0.98 | 200 | chatcmpl-387 | 37674 ms | 423 |
| Polling is confusing and incompatible | question | 0.90 | 200 | chatcmpl-291 | 17050 ms | 128 |

With the Portal vote included, crash/docs/webhook are unanimous across Gemini, Groq and Portal. The ambiguous polling item splits question (Gemini + Portal) vs feature (Groq), so the quorum still misses the expected bug label there; that correction note is recorded honestly and such split items stay held for a human.
- Dashboard: https://godson-droid.github.io/repositter/ - Demo video (current, public): https://youtu.be/6Ao9e7vKWUw - DoraHacks BUIDL: https://dorahacks.io/build/51339 - Community-projects PR: https://github.com/cortensor/community-projects/pull/224
- Video: Voice3 rebuild upload is pending (no mp4 was granted in this publishing run, and the old video was not re-uploaded); the current public video link above remains the published demo until the rebuild is uploaded and links are swapped.
