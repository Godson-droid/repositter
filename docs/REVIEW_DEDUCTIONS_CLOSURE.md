# Review deductions: what closed, what did not

Headline first, negatives beside it. RepoSitter is a Cortensor
Hackathon #5 entry on the OpenMinion SDK. It has no Aevum contract,
transaction or on chain activity, and none is claimed. The current
demo video on every current surface is https://youtu.be/sZb9w1C5e04.
Proof state: 653 collected tests passing, evidence verifier 28/28, live
probes 108/108, findings 1 maintainer confirmed merged, 5 filed
upstream, 14 self reported, 2 historical. Two external user runs recorded 19 Dec 2026 (Pax, docs/EXTERNAL_USER_RUN_2026_12_19.md), zero
revenue and zero GitHub stars at the 2026-12-19 check.

## Closed or materially narrowed

- Visuals: nine images are published, proof at a glance, findings
  matrix, closed loop, hosted classify hedge and five dashboard
  screenshots. Index: docs/VISUALS.md.
- Mock and recorded proof versus live path: the hosted service is
  live at https://repositter-classify.onrender.com with Portal Gemma
  primary and Gemini fallback. Classify hedges after 5 seconds and
  first success wins; pending Portal is recorded hedged out, never
  Portal success or dissent. Quorum now waits at most a 15 second
  grace after the first answered vote inside the 90 second ceiling,
  so one slow router cannot hold the judge path for the full
  deadline; pending votes are recorded grace exceeded, not success
  or dissent. Recorded and mock proofs stay labelled recorded and
  mock where they are used.
- Innovation in a crowded lane: classification alone is crowded.
  The differentiator is the closed loop joining repo label semantics
  learned from disjoint maintainer history, secondary taxonomy,
  quorum dissent, correction learning, approval gated writes and
  hash chained evidence. That does not make the classifier accurate
  on every fresh repository, and the holdouts below say so.
- Benchmark negatives framing: 81.1 percent is frozen expanded 90
  and exploratory after amendment, not a fresh holdout. Fresh
  holdouts are 48.5, 53.3 and 50.0 percent in the rows where those
  figures apply, v6 completed 33 of 56 with 23 errors counted wrong
  and 35.7 percent accuracy, and v8 guard confirmation was neutral
  at 42.4 and 40.5 percent. Full table: docs/BENCHMARK.md.
- Question recall: cause diagnosed and guard implemented. Offline
  rescore of existing labelled sets improved question recall from
  38.10 to 39.68 percent pooled and 53.33 to 60.00 percent on the
  v7 set, with false positives down. Those sets informed the guard,
  so this is in sample mechanism evidence, not a fresh holdout claim.
- Free tier fragility: Portal fallback proof is 7/7 deterministic
  scenarios, classify hedge is live, quorum grace bounds slow legs,
  all provider failure returns an error with attempts and no demo
  verdict substituted. Free tier caps can still exhaust every route.
- Silent no op: record and approved write paths verify read back
  content and fail loudly with named shortfalls. Proof scenarios
  4/4 caught, no network.
- Inline secret warning: inline api_key placeholders removed,
  api_key_env only, judge setup strips inherited inline keys, doctor
  redaction posture verified. Provider keys stay in server
  environment only.
- Users, pricing, stars and traction: stated honestly as zero
  external users, zero revenue, zero stars. Modelled cost is
  $0.2588 per 1000 issues. Proposed hosted pricing is $9 per
  repository per month and $29 team, explicitly untested and not a
  billing product. The 15 minute maintainer pilot in
  docs/MARKET_AND_PRICING.md is the external maintainer route: read
  only, own key, judge five reports against own labels, negative
  feedback welcomed and recorded as feedback, not a testimonial.

## Not closable before the deadline, stated plainly

- No external maintainer has used it yet. A pilot route is not a
  user, and no traction is manufactured.
- A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false. Earlier verified hosted classify wins were Gemini hedge wins with Portal hedged out.
- Real GitHub write closed 19 Dec 2026: approved `bug` label landed
  on scratch issue 1 after the policy hold, event 39928911846.
  See docs/REAL_WRITE_LANDED.md. Earlier stale credential failure
  remains published.
- Benchmark generalisation remains weak. The question guard has no
  fresh holdout confirmation.
- Confirmed findings remain 1 maintainer confirmed merged against
  5 filed, 14 self reported and 2 historical. Maintainer confirmation
  is external and cannot be closed locally.
- Pricing is a hypothesis until a maintainer pays. Nobody has.
