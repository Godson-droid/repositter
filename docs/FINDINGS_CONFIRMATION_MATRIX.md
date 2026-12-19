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
| Tool names in agent instructions leak into SDK internal structured decision calls, Groq rejects with HTTP 400 tool_use_failed (invented tool mechanism component of compound F19, diagnosed on 0.1.27; not the whole F19 finding) | Filed as https://github.com/openminion/openminion/issues/1230 on 2026-12-17. Maintainer wireindevice replied twice the same day, narrowed the attribution (two schema shapes, request bodies not retained, no reconstruction, no paid rerun), and kept the investigation and provider brain hold on the maintainer side. Narrowed evidence reply posted with redacted relay artifact referenced by hash. | Issue 1230 and its comments; local runs `runs/run-0127-retest2` to `runs/run-0127-retest5`, relay log error codes. |

| F2 default list and versionless lookup miss a pending skill | Filed as https://github.com/openminion/openminion/issues/1275 on 2026-12-18 after duplicate search. Related issue 329 is closed and issue 1159 is distinct. Maintainer review narrowed the finding and the broad list invisibility claim is withdrawn: a repository qualified `skill list` exposes the pending skill on openminion 0.1.27. The remaining narrow gap is the default list and versionless show, validate and debug lookup returning no skills or NOT_FOUND without pointing to the repository qualified view or admission step. No maintainer confirmation of the remaining gap is claimed. | Issue 1275 and evidence https://github.com/openminion/openminion/issues/1275#issuecomment-7831659403; FINDINGS.md F2; `scripts/judge_setup.py` carries the working ingest and admit path. |

| F7 memory.write canonicalizes a nonconforming key without stating it in the tool contract | Filed as https://github.com/openminion/openminion/issues/1280 on 2026-12-18. The write result returns the stored key in `data.key` on 0.1.27; the filed gap is contract guidance so matching logic uses that returned key. No maintainer confirmation is claimed. | Issue 1280; FINDINGS.md F7; census matches content and the returned slugified key. |
| F4 telemetry response shape and F8 internal call breakdown | Filed as https://github.com/openminion/openminion/issues/1281 on 2026-12-18. The issue asks for finish reason, tool call count, output byte count and empty recovery flag on LLM call events with no bodies, plus run stats aggregated by call purpose. No maintainer confirmation is claimed. | Issue 1281; FINDINGS.md F4 and F8; relay log counts every request. |
| F16 silent no op success | Filed as https://github.com/openminion/openminion/issues/1304 on 2026-12-19. An agent run can return API level success while doing nothing; the filed ask is effect based success semantics. No maintainer confirmation is claimed. | Issue 1304; FINDINGS.md F16; store read back is the record verdict in `runs/run-0127-record-proof/`. |

Engaged and narrowed on issues 1230 and 1275 is stronger than self
reported and weaker than confirmed. Neither remaining claim is
presented as maintainer confirmed. The workarounds are RepoSitter side and are
not presented as upstream fixes. F2 was reprobed locally on
2026-12-18 (`scripts/f2_pending_skill_repro.py`, global scope control
included, validate and debug recorded in `docs/F2_PATCH_PACK.md`) and maintainer ready patch proposals
for F2 sits unfiled in
`docs/FINDINGS_PATCH_PROPOSALS.md`; preparing a proposal is not
confirmation and nothing there has been filed or published.

## Self reported, reproduced locally with artifacts

| Finding | Local evidence |
| --- | --- |
| F1 bracketed IPv6 NO_PROXY breaks provider calls | Recurred on 0.1.27; run.py normalizes the bypass list. Duplicate of existing upstream issue 1157, so not filed again and not maintainer confirmed. |
| F3 chunked relay EMPTY_PROVIDER_RESPONSE | `runs/run-01-failed-chunked-relay/`, buffered relay in `repositter/relay.py` |
| F5 typed output fragility | Salvage plus identity restamp; classify logs flag salvages |
| F6 memory.write confirmation default | Declarative auto rule in config |
| F10 hostile default timeouts | Raised caps in config |
| F11 cwd anchored config, absolute paths | `scripts/judge_setup.py` regenerates per clone |
| F12 label vocabulary drift | Portal route filters labels; reports stay drafts |
| F13 repeated batch guard | Isolated record agent avoids the shape |
| F17 Groq tokens per minute collision | F18 pacer |
| F18 relay pacing | Zero 429 in paced probe; pacer unit tested |
| F19 compound daily token wall, search not census, invented tool mechanism | Counted self reported as a whole; only the invented tool mechanism component is filed as issue 1230 |
| F20 false ok in run summary | Record ok requires store verification |
| F21 Gemma reasoning floor at low max_tokens | Usable JSON at 512 and 1024, empty at 128; `runs/run-0127-portal-probe/proof.json` |
| F22 Portal classify route failure shapes | `runs/run-live-judge-demo/proof.json`, stub labelled, no key claimed |

## Historical, dated state kept as chronology

| Finding | Note |
| --- | --- |
| F14 smaller observations | Docs pin and submission repo notes superseded |
| F15 OpenRouter to Gemini economics | Route history; Gemini kept wired as fallback |

## Honest summary

22 numbered findings: 1 maintainer confirmed with merged fix, 5 filed
findings without maintainer confirmation (F2, F4, F7, F8 and F16 across
issues 1275, 1280, 1281 and 1304), 14 self reported with local artifacts
including compound F19, and 2 historical. Findings arithmetic: 1 confirmed (F9) + 5 filed findings (F2, F4, F7, F8 and F16) + 14 self reported (including compound F19) + 2 historical = 22. The five filed findings sit across four issues because F4 and F8 share issue 1281; a fifth filed issue, 1230, covers only the invented tool mechanism component of compound F19, so five filed issues touch six finding labels without double counting F19. Any surface claiming more maintainer confirmation than
this matrix is wrong. The F2 docs only PR pack is ready in
`docs/F2_DOCS_PR_PACK.md` for the maintainer accepted scope; it is not
yet a pull request and no maintainer confirmation is claimed. Other
proposals in `docs/FINDINGS_PATCH_PROPOSALS.md` remain prepared and
unconfirmed unless their issue link above says filed.
