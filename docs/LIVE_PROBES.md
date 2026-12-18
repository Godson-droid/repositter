# Live probe suite

Generated 2026-12-18T06:02:49Z by `scripts/live_probes.py --write-docs`. Proof: `runs/live-probes/proof.json`. Rerun: `.venv/bin/python scripts/live_probes.py --write-docs` (`--offline` skips the live network tier and says so).

**108/108 probes passed** across 9 clusters. No external write was made and no key was used or recorded: no provider key was present in the environment for this run, so the Portal probe is the live unauthenticated error shape plus the recorded token floor, never a claimed live model verdict.

## Honesty tiers

| Tier | Probes | Passed | Meaning |
|---|---:|---:|---|
| live_network | 27 | 27 | Real request to GitHub, Portal or dashboard in this run |
| local_deterministic | 47 | 47 | Real code, injected deterministic routers |
| recorded | 8 | 8 | Earlier live artifact rechecked, never called live |
| local_live_server | 26 | 26 | Real HTTP to the endpoint process on loopback |

## Clusters and the rival gap each closes

### github_multirepo_scan: 13/13

Rivals probe one repo or one endpoint. This scans three unrelated live repositories through the production GitHub client and checks normalisation, kind split, ordering and error shape per repo.

- PASS `github_multirepo_scan.01` [live_network] openminion/openminion repo shape: full_name=openminion/openminion open=476 (3322ms)
- PASS `github_multirepo_scan.02` [live_network] openminion/openminion scan normalised: fetched=10 first=#1275 (2548ms)
- PASS `github_multirepo_scan.03` [live_network] openminion/openminion scan contract: kinds=['issue', 'pull_request'] newest_first=True (0ms)
- PASS `github_multirepo_scan.04` [live_network] pallets/flask repo shape: full_name=pallets/flask open=4 (3061ms)
- PASS `github_multirepo_scan.05` [live_network] pallets/flask scan normalised: fetched=4 first=#6146 (3203ms)
- PASS `github_multirepo_scan.06` [live_network] pallets/flask scan contract: kinds=['issue', 'pull_request'] newest_first=True (0ms)
- PASS `github_multirepo_scan.07` [live_network] psf/requests repo shape: full_name=psf/requests open=264 (2210ms)
- PASS `github_multirepo_scan.08` [live_network] psf/requests scan normalised: fetched=10 first=#7662 (3581ms)
- PASS `github_multirepo_scan.09` [live_network] psf/requests scan contract: kinds=['issue', 'pull_request'] newest_first=True (0ms)
- PASS `github_multirepo_scan.10` [live_network] empty repo scan edge: own repo scan returns empty list, no crash, closed loop not faked on zero items (2691ms)
- PASS `github_multirepo_scan.11` [live_network] openminion issue 1275 fetch: issue 1275 state=open (3152ms)
- PASS `github_multirepo_scan.12` [live_network] nonexistent repo 404 shape: status=404 message recorded (850ms)
- PASS `github_multirepo_scan.13` [live_network] rate limit headroom stated: core limit=60 remaining=18 (951ms)

### closed_loop_live_items: 17/17

Live items from each repo are carried through classify, secondary category, repo semantics profile and maintainer correction learning, the closed loop rivals describe but do not exercise on fresh multi repo data.

- PASS `closed_loop_live_items.01` [live_network] openminion/openminion classify typed: #1275 demo labelled, category=bug (8ms)
- PASS `closed_loop_live_items.02` [live_network] openminion/openminion secondary domain: primary=bug secondary=None question_proposal=None (11ms)
- PASS `closed_loop_live_items.03` [live_network] openminion/openminion semantics profile: n=10 cells=['docs_surface', 'limitation', 'other', 'symptom_uncertainty'] (3ms)
- PASS `closed_loop_live_items.04` [live_network] openminion/openminion correction learning: cell=limitation corrections=1 original profile untouched (0ms)
- PASS `closed_loop_live_items.05` [live_network] pallets/flask classify typed: #6146 demo labelled, category=question (1ms)
- PASS `closed_loop_live_items.06` [live_network] pallets/flask secondary domain: primary=question secondary=None question_proposal=None (21ms)
- PASS `closed_loop_live_items.07` [live_network] pallets/flask semantics profile: n=4 cells=['docs_surface', 'explicit_change', 'other'] (0ms)
- PASS `closed_loop_live_items.08` [live_network] pallets/flask correction learning: cell=docs_surface corrections=1 original profile untouched (0ms)
- PASS `closed_loop_live_items.09` [live_network] psf/requests classify typed: #7662 demo labelled, category=bug (12ms)
- PASS `closed_loop_live_items.10` [live_network] psf/requests secondary domain: primary=bug secondary=None question_proposal=None (16ms)
- PASS `closed_loop_live_items.11` [live_network] psf/requests semantics profile: n=10 cells=['explicit_change', 'other', 'symptom_spec', 'symptom_uncertainty'] (63ms)
- PASS `closed_loop_live_items.12` [live_network] psf/requests correction learning: cell=symptom_uncertainty corrections=1 original profile untouched (4ms)
- PASS `closed_loop_live_items.13` [local_live_server] closed loop route over HTTP: 7 steps, gate held zero writes, consensus=question secondary=None (6ms)
- PASS `closed_loop_live_items.14` [local_live_server] closed loop correction and rival gaps: correction updates profile, rival gaps stated (0ms)
- PASS `closed_loop_live_items.15` [local_live_server] closed loop verifier hash: sha256 core hash plus approval manifest (0ms)
- PASS `closed_loop_live_items.16` [local_live_server] closed loop chat memory: chat turns=['explain', 'correction', 'summary'] (0ms)
- PASS `closed_loop_live_items.17` [local_live_server] closed loop invalid correction 400: invalid_request (34ms)

### classify_routes: 10/10

Portal first order, recorded fallback attempts, deadline and labelled demo mode are probed as contracts, so a capacity failure can never masquerade as a live verdict.

- PASS `classify_routes.01` [local_deterministic] demo fallback labelled not live: route=demo-heuristic (1ms)
- PASS `classify_routes.02` [local_deterministic] no provider 503 when demo off: no_provider_configured (1ms)
- PASS `classify_routes.03` [local_deterministic] portal first success: portal route, no fallback (0ms)
- PASS `classify_routes.04` [local_deterministic] fallback after portal failure recorded: portal attempt recorded, groq answered (1ms)
- PASS `classify_routes.05` [local_deterministic] all providers fail no demo substitution: 502, both attempts recorded, no demo substitution (0ms)
- PASS `classify_routes.06` [local_deterministic] all providers fail 502 with attempts: provider_unavailable (0ms)
- PASS `classify_routes.07` [local_deterministic] deadline bound stated: deadline honoured, mode=live (0ms)
- PASS `classify_routes.08` [local_deterministic] label vocabulary and identity restamp: labels normalised to vocabulary: ['bug', 'needs info'] (0ms)
- PASS `classify_routes.09` [local_deterministic] quorum no key demo labelled: labelled demo vote, no fake routers, no surrogate (1ms)
- PASS `classify_routes.10` [local_deterministic] quorum no key strict 503: strict mode 503 with no router key (0ms)

### portal_health_shape: 5/5

Portal gateway shape is probed live without a key and the recorded 512 versus 128 token floor is rechecked, separating measured gateway behaviour from a health check claim.

- PASS `portal_health_shape.01` [live_network] portal unauthenticated error shape: status=401 code=missing_api_key no key used or recorded (966ms)
- PASS `portal_health_shape.02` [live_network] published dashboard reachable: dashboard status=200 bytes=832 (1074ms)
- PASS `portal_health_shape.03` [local_deterministic] health shape no key: demo mode stated, routes listed, no browser keys (0ms)
- PASS `portal_health_shape.04` [local_deterministic] health booleans no values: presence boolean only, value never in health (0ms)
- PASS `portal_health_shape.05` [recorded] portal token floor recorded: recorded: 512 usable JSON, 128 starved (0ms)

### quorum_dissent_deadline: 10/10

Dissent preservation, tie precedence, confidence math, raising routers and deadline exceeded votes are each probed; a quorum that hides dissent or hangs on a slow router fails.

- PASS `quorum_dissent_deadline.01` [local_deterministic] unanimous consensus: 3 of 3 bug (1ms)
- PASS `quorum_dissent_deadline.02` [local_deterministic] majority dissent preserved: groq docs dissent kept, confidence 0.667 (1ms)
- PASS `quorum_dissent_deadline.03` [local_deterministic] tie broken by precedence stated: portal docs beats groq bug on tie, stated (0ms)
- PASS `quorum_dissent_deadline.04` [local_deterministic] single router stated single: one answered vote (0ms)
- PASS `quorum_dissent_deadline.05` [local_deterministic] all routers fail votes carried: both failed votes carried (0ms)
- PASS `quorum_dissent_deadline.06` [local_deterministic] deadline slow router recorded: returned in 0.30s, late vote recorded not counted (301ms)
- PASS `quorum_dissent_deadline.07` [local_deterministic] raising router absorbed: raising router absorbed as failed vote (3ms)
- PASS `quorum_dissent_deadline.08` [local_deterministic] non vote return absorbed: non vote return recorded as failure (1ms)
- PASS `quorum_dissent_deadline.09` [local_deterministic] env routers empty without keys: hosted quorum never uses surrogate (0ms)
- PASS `quorum_dissent_deadline.10` [local_deterministic] env routers portal only with key: key presence gates router list (0ms)

### secondary_correction: 11/11

Secondary category promotion thresholds, the docs guard, spec assertion blocking and correction learning with wrong repo and no op rejection are probed as one learning loop.

- PASS `secondary_correction.01` [local_deterministic] promotion fires on profile evidence: docs to feature with recorded evidence (0ms)
- PASS `secondary_correction.02` [local_deterministic] promotion blocked below threshold: weak profile, no silent promotion (0ms)
- PASS `secondary_correction.03` [local_deterministic] secondary question proposal: uncertain symptom held as secondary question (0ms)
- PASS `secondary_correction.04` [local_deterministic] spec assertion blocks question proposal: hard bug evidence not softened to question (0ms)
- PASS `secondary_correction.05` [local_deterministic] docs guard blocks question proposal: docs surface stays docs (0ms)
- PASS `secondary_correction.06` [local_deterministic] v7 semantics promotion fires: cell=interrogative promoted (0ms)
- PASS `secondary_correction.07` [local_deterministic] correction learning updates profile: correction learned, history untouched (0ms)
- PASS `secondary_correction.08` [local_deterministic] correction wrong repo rejected: wrong repo and bad category rejected (0ms)
- PASS `secondary_correction.09` [local_deterministic] chat correction recorded held: correction recorded, write held (1ms)
- PASS `secondary_correction.10` [local_deterministic] noop correction not recorded: no learning inflation (0ms)
- PASS `secondary_correction.11` [local_deterministic] held label follows correction: held label follows maintainer correction (1ms)

### maintainer_chat: 13/13

Chat is probed across grounded intents, verdict memory, correction, comparison and the never write gate, not a single happy path question.

- PASS `maintainer_chat.01` [local_deterministic] help intent: intent=help grounding=chat capabilities (0ms)
- PASS `maintainer_chat.02` [local_deterministic] benchmark grounded: intent=benchmark grounding=docs/BENCHMARK.md (2ms)
- PASS `maintainer_chat.03` [local_deterministic] findings grounded: intent=findings grounding=FINDINGS.md (0ms)
- PASS `maintainer_chat.04` [local_deterministic] gate never writes: intent=gate grounding=approval gate proof (0ms)
- PASS `maintainer_chat.05` [local_deterministic] routes grounded: intent=routes grounding=docs/PORTAL_ROUTE.md (0ms)
- PASS `maintainer_chat.06` [local_deterministic] memory grounded: intent=memory grounding=record stage proof (0ms)
- PASS `maintainer_chat.07` [local_deterministic] classify via chat: classify through quorum shape, dissent shown (0ms)
- PASS `maintainer_chat.08` [local_deterministic] explain dissent: dissenter named (0ms)
- PASS `maintainer_chat.09` [local_deterministic] who dissented: Dissent preserved: verdict 1: groq voted question. (0ms)
- PASS `maintainer_chat.10` [local_deterministic] compare verdicts: both verdicts compared with dissent (0ms)
- PASS `maintainer_chat.11` [local_deterministic] summary counts: This conversation: 1 verdicts (bug 1, feature 0, docs 0, question 0), 1 with dissent prese (0ms)
- PASS `maintainer_chat.12` [local_deterministic] notes roundtrip: note stored in conversation and recalled (0ms)
- PASS `maintainer_chat.13` [local_deterministic] malformed history absorbed: non list history treated as empty (0ms)

### endpoint_security_failure: 22/22

The hosted judge endpoint is probed over real HTTP for validation, CORS, rate limiting, body caps, traversal, security headers and secret scrubbing.

- PASS `endpoint_security_failure.01` [local_live_server] health over HTTP: health over HTTP with request id (5ms)
- PASS `endpoint_security_failure.02` [local_live_server] classify demo over HTTP: demo classify labelled over HTTP (5ms)
- PASS `endpoint_security_failure.03` [local_live_server] quorum demo labelled over HTTP: demo quorum labelled over HTTP, no fake routers (2ms)
- PASS `endpoint_security_failure.04` [local_live_server] chat over HTTP: benchmark (1ms)
- PASS `endpoint_security_failure.05` [local_live_server] api prefix route: api prefix health (1ms)
- PASS `endpoint_security_failure.06` [local_live_server] unknown route 404: 404 shape (2ms)
- PASS `endpoint_security_failure.07` [local_live_server] GET classify 405: method_not_allowed (3ms)
- PASS `endpoint_security_failure.08` [local_live_server] invalid JSON 400: 400 shape (1ms)
- PASS `endpoint_security_failure.09` [local_live_server] title required: title_required (2ms)
- PASS `endpoint_security_failure.10` [local_live_server] invalid kind: invalid_kind (2ms)
- PASS `endpoint_security_failure.11` [local_live_server] invalid number: invalid_number (2ms)
- PASS `endpoint_security_failure.12` [local_live_server] bad repo slug coerced: bad repo slug coerced, not trusted (4ms)
- PASS `endpoint_security_failure.13` [local_live_server] body too large 413: 413 cap (1ms)
- PASS `endpoint_security_failure.14` [local_live_server] CORS allowlist: allowlisted origin echoed exactly (3ms)
- PASS `endpoint_security_failure.15` [local_live_server] CORS denied preflight: origin_not_allowed (3ms)
- PASS `endpoint_security_failure.16` [local_live_server] security headers: nosniff, frame deny, no referrer, request id (1ms)
- PASS `endpoint_security_failure.17` [local_live_server] HEAD health: HEAD no body (2ms)
- PASS `endpoint_security_failure.18` [local_live_server] path traversal blocked: status=404 (1ms)
- PASS `endpoint_security_failure.19` [local_live_server] chat message required: 400 shape (2ms)
- PASS `endpoint_security_failure.20` [local_live_server] rate limit 429: codes=[200, 200, 429] then 429 with Retry-After (15ms)
- PASS `endpoint_security_failure.21` [local_live_server] secret scrubbed over HTTP: configured secret scrubbed from response (14ms)
- PASS `endpoint_security_failure.22` [local_deterministic] scrub nested payload: nested scrub (0ms)

### recorded_verifier: 7/7

Recorded SDK stage proofs and the offline evidence verifier are rechecked in the same run, so live, local and recorded evidence cannot drift apart silently.

- PASS `recorded_verifier.01` [recorded] recorded scan 25 deterministic: 25 fetched, deterministic (0ms)
- PASS `recorded_verifier.02` [recorded] recorded classify typed: PR 1202 category=docs (0ms)
- PASS `recorded_verifier.03` [recorded] recorded record read back: silent refusal caught, retry landed (0ms)
- PASS `recorded_verifier.04` [recorded] recorded propose held zero writes: held at gate, zero writes (0ms)
- PASS `recorded_verifier.05` [recorded] recorded resume one mock zero real: exactly one mock write (0ms)
- PASS `recorded_verifier.06` [recorded] evidence verifier checks pass: 24/24 verifier checks (live probe check validated separately) [] (673ms)
- PASS `recorded_verifier.07` [recorded] recorded proofs carry no secret: secret pattern hits=[] (1ms)
