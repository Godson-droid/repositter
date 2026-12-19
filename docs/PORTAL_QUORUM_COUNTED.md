# Hosted Portal quorum vote counted, 19 Dec 2026

RepoSitter recorded a hosted quorum result in which the Portal Gemma vote was counted in the returned consensus. It was not hedged out and did not expire under quorum grace.

## Evidence

- Endpoint: `https://repositter-classify.onrender.com/quorum`
- Called: `2026-12-19T18:29:18.058423+00:00`
- Hosted request: `2c141e3a7e234115`
- HTTP status: 200
- Client elapsed: 65.617 seconds
- Server quorum elapsed: 64.891 seconds
- Portal completion requested: true
- Quorum grace: 80.0 seconds
- Deadline: 90.0 seconds
- Consensus: docs, agreement single, confidence 1.0
- Portal vote counted: true
- Portal vote: docs, medium, 64.888 seconds
- Portal completion: `chatcmpl-946`
- Portal gateway request: `gw-fba32aad-ce84-4e46-b386-fd5a31f7f096`
- Portal attempt: HTTP 200, finish stop, 418 characters, max_tokens 768, 64.881 seconds
- Gemini vote: failed honestly with HTTP 503 after 0.638 seconds, so agreement is single rather than unanimous
- Dissent: none among successful votes
- Report: category docs, priority medium, suggested label documentation

Machine readable artifacts:

- `runs/hosted-portal-quorum/landed.json`
- `runs/hosted-portal-quorum/attempt-1.json`

A second attempt to obtain two successful votes failed and is preserved rather than hidden: hosted request `a98fcfc9b2604856`, Portal timeout at 88.117 seconds and Gemini HTTP 503, in `runs/hosted-portal-quorum/attempt-2.json`. The first counted Portal quorum vote above remains the landed record.
