# Hosted live judge path and deploy pack

One hosted service closes the rival hosted demo gap: a judge opens the
dashboard, sees live service status, classifies a recorded or pasted
issue live, runs the Portal, Gemini and Groq quorum, chats with memory,
and runs the closed loop moat flow. No install, no key in the browser,
no GitHub write.

Status: live at https://repositter-classify.onrender.com on Render free
plan, deployed 2026-12-18. The Pages dashboard defaults to this endpoint
with no query parameter. Providers configured server side: Portal Gemma
primary and Gemini fallback; Groq and OpenRouter are not configured.
Live smoke 2026-12-18: `GET /health` 200 live, portal and gemini true;
dashboard `POST /classify` 200 in 9.965s (dated 2026-12-18 smoke call; later 2026-12-19 calls 5.68s classify, 15.933s quorum, different calls). Portal Gemma started first,
Gemini hedged in after 5s and won with bug, and the pending Portal
attempt was recorded hedged out, not as Portal success or dissent.
`POST /quorum`, `POST /chat` and `POST /demo/closed-loop` also returned
200 live in hosted smoke, with fallback attribution preserved where
Gemini carried the verdict. Portal inference success is not claimed
from that smoke. Proof state: 653 collected tests passing, evidence verifier
28/28, live probes 108/108, CI green. Local
proof remains `runs/hosted-live/proof.json`, 15 of 15 checks.

## What the service does

`repositter/endpoint.py`, stdlib only, pydantic for the typed report.
The hosted image does not install the OpenMinion SDK and cannot reach
agent tooling; the SDK pipeline remains the repository proof.

| Route | Behaviour |
| --- | --- |
| `GET /health` | Mode live or demo, provider presence only, fallback order, quorum routers, limits. Never a key value. |
| `POST /classify` | Portal Gemma configured first server side when `CORTENSOR_API_KEY` is set, with Gemini as the hosted hedge fallback. Groq is not hosted and OpenRouter code is not configured on the hosted service. Default hedge 5 seconds. `prefer_portal_completion: true` delays the hedge to 80 seconds, starts Portal at max_tokens 768 with an 88 second provider timeout with a concise JSON only instruction, and keeps the same 90 second ceiling. Every attempt recorded. All live routes failing is a 502 with attempts, never a demo substitute. |
| `POST /quorum` | Configured routers vote concurrently under a 90 second ceiling with a 15 second grace after the first answered vote. Dissent, failures, grace exceeded pending votes and latency kept; pending votes are not success or dissent. |
| `POST /chat` | Grounded maintainer chat with multi turn memory. Classify turns use the hosted quorum. Chat never executes a write. |
| `POST /demo/closed-loop` | Integrated moat flow, below. |
| `GET /` | Built dashboard when `web/dist` is present beside the service, else health JSON. |

Demo mode: with no provider key configured, classify, quorum and chat
classify answer from the deterministic signal heuristic, labelled
demo in the payload, the model field and the dashboard. Forced demo
mode (`REPOSSITTER_DEMO_MODE=1`) overrides configured keys.

## Portal fragility fallback matrix

Classify starts Portal Gemma first and hedges the next provider in
after 5 seconds, or immediately when Portal fails. First success wins
inside the 90 second ceiling. Deterministic proof with opener
injection and provider stubs, no keys and no network:
`scripts/portal_fallback_proof.py`, artifact
`runs/review-closure-2026-12-19/portal-fallback-proof.json`, 7 of 7
cases passed. The pending case scales the hedge to 0.05 seconds for
speed and separately asserts the production default is 5 seconds.

| Portal outcome | Behaviour | Recorded result |
| --- | --- | --- |
| Still pending when the hedge fires (timeout shaped hang) | Gemini starts at the hedge delay and can win first | Winner route gemini, fallback used, Portal attempt `hedged_out` and not counted as success or dissent; never presented as Portal success |
| Transport timeout | One transient retry at the same 512 token budget, then Portal raises and fallback starts at once | Both timeout attempts preserved with `transient_retry` on the first; Gemini winner, Portal in `fallback_from` |
| HTTP 429 or 503 capacity answer | One transient retry at the same 512 token budget, then Portal raises and fallback starts at once | Both attempts preserved with their status and error code; Gemini winner |
| Empty reasoning, finish reason length at 512 | One retry at 1024 tokens | Budgets 512 then 1024 recorded; Portal wins on the retry and Gemini never starts |
| Valid Portal reply at 512 | Portal wins before the hedge | Winner route portal-gemma with completion id; fallback not used, Gemini recorded not started |
| Every configured provider fails | No further route is invented | 502 `provider_unavailable` with every attempt recorded and no demo verdict substituted, even when demo fallback is enabled. Demo labelling applies only when no provider key is configured or demo mode is forced |

Hardening: per client rate limits (20 model, 60 chat per minute by
default), global model cap, concurrency cap of 4 with 503 busy,
64 KiB body cap, strict field validation, per route deadlines
(classify, quorum and chat 90s ceilings, quorum 15s grace after first answered vote, per attempt provider cap 75s; Portal starts first and fallback hedges in after 5s or immediate Portal failure, first success wins, pending attempts recorded as hedged out rather than Portal success or dissent), exact CORS
allowlist (dashboard origin plus localhost unless disabled), security
headers, request ids, secret and bearer scrubbing of every response,
and logs with method, path, status and latency only.

## Closed loop moat flow

`POST /demo/closed-loop` with `{repo, number, kind, title, body}` and
optional `correction_category` and `profile_sample` runs seven steps
in one response, each stating the rival gap it closes:

1. Repo label semantics profile: surface cell and prior from a caller
   supplied labelled sample, or clearly labelled illustrative seed
   rows when none is supplied. Generic classifiers have no repo
   memory to condition on.
2. Taxonomy and secondary category: boundary issues carry a second
   category instead of one forced wrong label.
3. Quorum dissent deadline: live routers vote concurrently, dissent
   and failures preserved; demo mode is one labelled heuristic vote.
4. Approval gate: proposed labels held, zero GitHub writes, chat
   cannot execute a write.
5. Correction learning updates the profile: before and after cell
   counts and corrections applied shown. Static demos learn nothing.
6. Chat memory: why the verdict won, the correction recorded, and a
   conversation summary recalled in the same flow.
7. Verifier hashes: SHA256 over the canonical result core plus the
   approval artifact manifest hash when present, recomputable by a
   judge.

The dashboard carries the same flow in the Closed loop panel, with
the gap each feature creates stated beside it.

## Deploy pack, exact steps

Boundary: creating the Render service and entering secret values is
an account action for the owner. Everything else is prepared.

1. Push this repository tree to GitHub main, including `render.yaml`,
   `Dockerfile`, `.dockerignore`, `requirements-hosted.txt`,
   `repositter/`, `scripts/classify_server.py` and the `web/` dashboard
   source. `web/dist` is not committed; the multi stage Dockerfile
   builds it from committed source inside the image, so a clean
   checkout deploys with no local prebuild.
2. In Render, New, Blueprint, select the repository. The blueprint
   creates web service `repositter-classify`, Docker runtime, free
   plan, health check `/health`, auto deploy off.
3. Set the three secret environment variables in the Render
   dashboard when prompted: `CORTENSOR_API_KEY` (Portal Gemma,
   primary), `GEMINI_API_KEY`, `GROQ_API_KEY`. Any subset works;
   Portal alone gives live classify and a single router quorum.
   Never put values in `render.yaml`, the dashboard or chat.
4. Deploy. Note the service base URL Render assigns.
5. Verify live, from any machine:

```bash
curl https://<service>/health
python3 scripts/hosted_proof.py --base-url https://<service> --expect-live
curl -X POST https://<service>/classify -H 'Content-Type: application/json' \
  -d '{"repo":"openminion/openminion","number":0,"kind":"issue","title":"Crash on startup","body":"traceback after upgrade"}'
curl -X POST https://<service>/demo/closed-loop -H 'Content-Type: application/json' \
  -d '{"repo":"openminion/openminion","title":"Docs: add polling example for webhook retries","body":"documentation example needed"}'
```

Health must show mode live, primary route portal-gemma when the
Portal key is set, and no key value anywhere. The proof script must
pass every check including live provider configured.

6. Dashboard attachment: the Pages build defaults to
   `https://repositter-classify.onrender.com` in
   `web/src/lib/liveEndpoint.ts`, health checks it live first, and
   tolerates a free tier cold start with a waking state. Override only
   when needed with `?api=<service base URL>`, `?api=off` for replay
   only on that page load, or `VITE_REPOSITTER_ENDPOINT` at build time.
7. Service URL is published in README, JUDGE and DEMO after the live
   smoke above. Keep BUIDL wording in step with the same facts.
8. Rollback: Render, service, Deploys, roll back to the previous
   deploy; or remove the `?api=` link and dashboard endpoint config,
   which returns judges to recorded replay with no data loss. The
   service holds no state worth keeping.

Free tier honesty: the service sleeps when idle and the first health
check can take about a minute. The dashboard says waking, retries,
and keeps recorded replay available throughout. A paid instance or a
keep warm ping removes the cold start; neither is claimed here.

## Local proof

```bash
python3 scripts/hosted_proof.py          # loopback, demo mode, 15 checks
python3 scripts/classify_server.py --port 8765
curl http://127.0.0.1:8765/health
```

With provider keys in the local environment the same server answers
live; keys stay in that process environment only.


Hard wall deadline: classify, quorum and chat return by 91 seconds even if a provider thread hangs. Provider and route workers are daemon threads; at the deadline the handler returns 504 with attempts recorded, releases its concurrency slot, and discards any late worker result. No demo verdict is substituted; the dashboard recorded replay remains the fallback.


## Portal completion closure, 2026-12-19

The default 5 second hedge optimises judge latency, but recorded Portal
legs took 17 to 64 seconds, so Gemini normally wins before Portal can
complete. That made a genuine hosted Portal completion unlikely even
when Portal was healthy. Completion mode fixes the measurement shape
without weakening attribution:

- Dashboard checkbox or `prefer_portal_completion: true` delays the
  fallback hedge to 80 seconds, reserving the final slice of the
  90 second ceiling for fallback. Portal starts at max_tokens 768 in
  this mode, rather than spending most of the ceiling at 512 and then
  having too little time left for the empty reasoning retry. The
  Portal instruction also caps summary and next action at 25 words
  each and asks for JSON only; schema, deadline and attribution are
  unchanged. Default classify still starts Portal at 512.
- One Portal classify runs at a time per process. Queued callers wait
  at most 20 seconds by default, and queue wait is recorded. A queue
  timeout is a recorded 503 attempt, not a hidden failure.
- Capacity retry honours `Retry-After` when the wait leaves at least
  10 seconds of useful Portal budget. If it does not, the retry is
  skipped and the reason is recorded instead of hammering the gateway.
- Attempt ledger version 2 records route, model, status, error code,
  request identifier, completion identifier, queue wait, start offset,
  finish offset and nested Portal attempt seconds.
- Response fields `portal_completion_requested` and
  `portal_completion_achieved` separate intent from evidence. Achieved
  is true only when the winner route is `portal-gemma`.

A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false. The claim changed after that live deployed completion mode call returned
`winner_route: portal-gemma` with a completion identifier and attempt
ledger that can be read back.


Quorum Portal wait mode uses the same `prefer_portal_completion: true`
flag on `POST /quorum`: Portal starts at max_tokens 768 with the same
concise output instruction, and grace becomes 80 seconds after the first
answered vote inside the 90 second ceiling, while chat keeps the
15 second grace. Portal quorum votes now carry attempts, status and
request identifier. Classify Portal finishes are recorded in a bounded
in memory evidence registry exposed through health as
`last_portal_outcome`; a late finish is evidence, never a rewritten
verdict. Transient Portal retry now needs more than Retry-After plus
25 seconds of caller budget, and empty reasoning retry needs at least
30 seconds remaining, so doomed orphan retries do not consume Portal
capacity.
