# Findings confirmation matrix

Purpose: separate what a maintainer confirmed, what was merged, what
is filed, and what is self reported, so no reader has to
take the findings count on trust. Prepared 2026-12-18 from
FINDINGS.md and its audit table. Self reported does not mean
unverified: each row names the local artifact or reproduction. It
means no upstream maintainer has confirmed that row.

## Maintainer confirmed or merged

| Finding | Status | Evidence |
| --- | --- | --- |
| F9 memctl fails without memory.yaml | Maintainer confirmed the bug and accepted the fix contract; fix merged | Issue https://github.com/openminion/openminion/issues/805 and fix PR https://github.com/openminion/openminion/pull/815, approved and merged 2026-11-27, merge commit 488cfff. Issue 805 stays open awaiting maintainer published release verification. |

That is the only maintainer confirmed finding. Label agreement is not
confirmation: maintainer labels on issues
https://github.com/openminion/openminion/issues/770,
https://github.com/openminion/openminion/issues/779,
https://github.com/openminion/openminion/issues/780 and
https://github.com/openminion/openminion/issues/769 agreed with the
classifier head label, which evidences classification on real items,
not endorsement of RepoSitter or its findings.

## Filed upstream, not maintainer confirmed

| Finding | Status | Evidence |
| --- | --- | --- |
| Tool names in agent instructions leak into SDK internal structured decision calls, Groq rejects with HTTP 400 tool_use_failed (F19 mechanism, diagnosed on 0.1.27) | Filed as https://github.com/openminion/openminion/issues/1230 on 2026-12-17. Maintainer wireindevice replied twice the same day, narrowed the attribution (two schema shapes, request bodies not retained, no reconstruction, no paid rerun), and kept the investigation and provider brain hold on the maintainer side. Narrowed evidence reply posted with redacted relay artifact referenced by hash. | Issue 1230 and its comments; local runs `runs/run-0127-retest2` to `runs/run-0127-retest5`, relay log error codes. |

| F2 skill ingest succeeds but list, show, validate and debug report NOT_FOUND until admission | Filed as https://github.com/openminion/openminion/issues/1275 on 2026-12-18 after duplicate search. Related issue 329 is closed and issue 1159 is distinct. Reproduced again locally on openminion 0.1.27 in a fresh home: project ingest with `--repository-root` pointing at a git checkout returned ok true, skill id `triage_rubric`, version hash and warning `admission.pending`; `skill list` then printed no skills found and `skill show triage_rubric` returned NOT_FOUND. No maintainer confirmation is claimed. | Issue 1275; local reproduction in `docs/F2_UPSTREAM_ISSUE_DRAFT.md`; FINDINGS.md F2; `scripts/judge_setup.py` carries the working ingest and admit path. |

Engaged and narrowed on issue 1230 is stronger than self reported and
weaker than confirmed. Issue 1275 is newly filed and is not presented
as maintainer confirmed. The workarounds are RepoSitter side and are
not presented as upstream fixes.

## Self reported, reproduced locally with artifacts

| Finding | Local evidence |
| --- | --- |
| F1 bracketed IPv6 NO_PROXY breaks provider calls | Recurred on 0.1.27; run.py normalizes the bypass list |
| F3 chunked relay EMPTY_PROVIDER_RESPONSE | `runs/run-01-failed-chunked-relay/`, buffered relay in `repositter/relay.py` |
| F4 telemetry omits debug content | Relay log and capture relay; no SDK change observed |
| F5 typed output fragility | Salvage plus identity restamp; classify logs flag salvages |
| F6 memory.write confirmation default | Declarative auto rule in config |
| F7 memory key rewriting | Census matches content and slugified key |
| F8 internal request multiplication | `runs/relay.log` counts every request |
| F10 hostile default timeouts | Raised caps in config |
| F11 cwd anchored config, absolute paths | `scripts/judge_setup.py` regenerates per clone |
| F12 label vocabulary drift | Portal route filters labels; reports stay drafts |
| F13 repeated batch guard | Isolated record agent avoids the shape |
| F16 silent no op success | Store read back is the record verdict; `runs/run-0127-record-proof/` |
| F17 Groq tokens per minute collision | F18 pacer |
| F18 relay pacing | Zero 429 in paced probe; pacer unit tested |
| F20 false ok in run summary | Record ok requires store verification |
| F21 Gemma reasoning floor at low max_tokens | Usable JSON at 512 and 1024, empty at 128; `runs/run-0127-portal-probe/proof.json` |
| F22 Portal classify route failure shapes | `runs/run-live-judge-demo/proof.json`, stub labelled, no key claimed |

## Historical, dated state kept as chronology

| Finding | Note |
| --- | --- |
| F14 smaller observations | Docs pin and submission repo notes superseded |
| F15 OpenRouter to Gemini economics | Route history; Gemini kept wired as fallback |

## Honest summary

22 numbered findings: 1 maintainer confirmed with merged fix, 2 filed
upstream without maintainer confirmation (issue 1230 engaged and
narrowed; F2 issue 1275 newly filed after duplicate search), 17 self
reported with local artifacts, 2 historical. Any surface claiming more maintainer
confirmation than this matrix is wrong.
