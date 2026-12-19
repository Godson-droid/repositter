# Visuals

Images for the DoraHacks submission and README, all in `docs/assets/`.
Two kinds, labelled honestly: real dashboard screenshots copied from
`web/docs/screenshots/`, and summary cards generated from the recorded
proof figures. The screenshots were recaptured 2026-12-19 from the
current dashboard build (SDK openminion 0.1.27, 653 collected tests passing in
the hero); the cards carry the same recorded numbers and are
regenerated from scratch by `scripts/make_proof_visual.py`, never
patched over an older image. Nothing here is a mockup of a result
that did not happen.

## Summary cards (generated from recorded facts, 1600 x 900)

![Proof at a glance](assets/proof-at-a-glance.png)

`assets/proof-at-a-glance.png` — 653 collected tests passing, offline
evidence verifier 28/28, live probes 108/108 across 9 clusters, hosted
classify HTTP 200 in 9.965s (dated 2026-12-18 smoke call; later 2026-12-19 calls 5.68s classify, 15.933s quorum, different calls) with Gemini hedged in after 5s.

![Findings confirmation matrix](assets/findings-matrix.png)

`assets/findings-matrix.png` — 22 numbered findings: 1 maintainer
confirmed with merged fix, 5 filed upstream without maintainer
confirmation (issues 1230, 1275, 1280, 1281, 1304), 14 self reported,
2 historical. Detail: docs/FINDINGS_CONFIRMATION_MATRIX.md.

![The closed loop](assets/closed-loop.png)

`assets/closed-loop.png` — scan, classify, record, propose behind the
approval gate with zero writes at hold, then read back verification.

![Hosted classify hedge](assets/hosted-classify-hedge.png)

`assets/hosted-classify-hedge.png` — hosted classify timeline from the
2026-12-18 live smoke: Portal Gemma configured first server side, Gemini hedges in
after 5s and carries the verdict, HTTP 200 at 9.965s (dated 2026-12-18 smoke call; later 2026-12-19 calls 5.68s classify, 15.933s quorum, different calls), pending Portal attempt
recorded as hedged out, not Portal success or dissent. Earlier Portal wait quorum grace exceeded after 70.848s; a genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false.

## Dashboard screenshots (real captures, copied from web/docs/screenshots/)

![Dashboard desktop](assets/dashboard-desktop.png)

`assets/dashboard-desktop.png` (1440 x 900) — dashboard landing view.

![Dashboard triage](assets/dashboard-triage.png)

`assets/dashboard-triage.png` (1440 x 900) — triage reports view with 653 collected tests passing and V13 guard confirmed visible.

![Dashboard approval gate](assets/dashboard-approval-gate.png)

`assets/dashboard-approval-gate.png` (1440 x 900) — approval gate view.

![Dashboard findings](assets/dashboard-findings.png)

`assets/dashboard-findings.png` (1440 x 900) — findings view.

![Dashboard mobile](assets/dashboard-mobile.png)

`assets/dashboard-mobile.png` (390 x 844) — mobile top view.

Live dashboard: https://godson-droid.github.io/repositter/
Hosted classify service: https://repositter-classify.onrender.com
Market, pricing and the maintainer pilot: docs/MARKET_AND_PRICING.md
