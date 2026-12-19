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
same four items and grounded answers, plus Classify live against a
locally run endpoint with the judge's own key in that local process
environment. It replays recorded proof for the quorum panel, it
does not call a model from the browser and no key is exposed.

## Tests

646 collected tests passing, including quorum majority with dissent preserved,
unanimous and single agreement, tie broken by precedence and stated,
router failure tolerated, all routers failing raises, concurrent
latency, chat grounded intents, chat explaining dissent, chat
classify through the quorum, multi turn compare, summary, verdict
references, correction and note memory, the Portal quorum proof
refusal without a key, and the recorded proof shape.

Benchmark v4: repo taxonomy profile from disjoint maintainer history, frozen 81.1 percent, feature recall 95.0 percent, fresh holdout 48.5 percent, question and docs weak. See docs/BENCHMARK.md.
V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands.

V6 symptom stated maintainer question was preregistered and published as an infrastructure blocked negative result: free tier caps left the later completion pass at 33 of 56 rows completed with 23 errors counted wrong, accuracy 35.7 percent and question recall 8.3 percent on that proof, prior default stands. V7 repo label semantics preregistered: fresh holdout 54, question recall 43.3 percent, secondary question recall 73.3 percent, docs guard exploratory accuracy 50.0 percent, maintainer correction learning on approval.
