# External user run, 19 Dec 2026

Two external user runs are recorded for 19 Dec 2026 (Pax and Samuel). This file records Pax's run: Pax, an outside user, ran the
hosted RepoSitter demo on 19 Dec 2026 with no sign in and no GitHub
writes. This is one of those two external user runs, not a completed maintainer
pilot scorecard, not willingness to pay evidence, and not revenue.
Pricing remains proposed and untested. Alex Chernysh is not counted
as a user: he read the project, starred the repository and added it
to a catalog, and declined the pilot.

## Classify calls

Pax classified five openminion/openminion issues through the hosted
classify endpoint. Each call returned in 5.7 to 6.3 seconds.

| Issue | Verdict | Request |
| --- | --- | --- |
| 1304 | question | `b8d26adfad404be1` |
| 1303 | bug | `264d4ec16d7d48f4` |
| 1301 | bug | `614ab02382074ece` |
| 1299 | bug | `431955c0375443bd` |
| 1289 | bug | `8a9b54d52c9c4cde` |

On issue 1289 the maintainer label is enhancement, so the bug verdict
is a recorded disagreement with the maintainer taxonomy, kept visible
rather than edited into agreement.

## Quorum and closed loop calls

- Quorum returned bug in 16.062 seconds, request `6eceeb297f1645a6`.
- Closed loop on issue 1304 returned docs in 5.691 seconds, request
  `aa22eceed6de4db5`. That differs from the standalone classify
  question verdict on the same issue, and both results stand as
  recorded.

## Provider attribution

All seven calls in this external run were carried by Gemini after the
5 second hedge. Portal completion was not achieved in these seven
calls. A genuine hosted Portal completion landed separately on
19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753
seconds, completion chatcmpl-889, Gemini not started and fallback
false. See docs/PORTAL_COMPLETION_LANDED.md.

## What this proves and what it does not

Proven: outside users could run the hosted demo with no sign in
and no writes, classify five real openminion issues, run quorum and
the closed loop, and get typed verdicts with request identifiers and
honest provider attribution, including one disagreement with a
maintainer label.

Not proven: maintainer pilot agreement, repeat usage, willingness to
pay, or revenue. Proposed pricing remains $9 per repository per
month and $29 per team per month, untested.
