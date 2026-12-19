# Findings confirmation sprint

Prepared 2026-12-19 after the full field sweep placed RepoSitter seventh
at 89, with findings confirmation depth the clearest deduction. This
document prepares exact maintainer decision asks. It sends nothing.
No upstream comment, issue or pull request should be sent from these
drafts without Godson seeing the exact text and approving that action.

## Status that must not move without external evidence

22 numbered findings: 1 maintainer confirmed with merged fix, 5 filed
upstream without maintainer confirmation of the remaining claims, 14 self
reported with local artifacts, and 2 historical.

Only F9 is confirmed and merged. Maintainer engagement, narrowing,
substantive acceptance of a bounded proposal, label agreement and a
prepared patch are each weaker than confirmation and must stay labelled
that way.

## Ranked confirmation value

| Rank | Finding | Status | Next honest step |
| ---: | --- | --- | --- |
| 1 | F9 memctl fails without memory.yaml | Confirmed, fix merged | Maintainer release verification only |
| 2 | F2 pending skill guidance | Filed 1275, narrowed, not confirmed | Verify accepted scope, then one remedy only |
| 3 | Tool name leak, invented tool mechanism component of compound F19 | Filed 1230, engaged and narrowed, not confirmed | Maintainer investigation and smallest scope |
| 4 | F4 telemetry response shape | Filed 1281, not confirmed | Maintainer field and emit site decision |
| 5 | F8 internal request multiplication | Measurement self reported, stats proposal filed 1281 | Maintainer purpose aggregation decision |
| 6 | F7 memory key canonicalization | Filed 1280, not confirmed | Maintainer documentation wording decision |
| 7 | F1 bracketed IPv6 NO_PROXY | Self reported, duplicate of issue 1157, not filed | No duplicate filing |
| 8 | F16 silent no op success | Filed as issue 1304, not maintainer confirmed | Await maintainer review |
| 9 | F20 false ok summary | Self reported, fixed RepoSitter side | No upstream defect claim without reframing |
| 10 | F3 chunked relay empty response | Self reported | Isolate framing interaction before filing |
| 11 | F5 typed output fragility | Self reported, narrowed | Maintainer appetite on retry semantics |
| 12 | F18 relay pacing | Self reported measured solution | No confirmation needed |
| 13 | F17 Groq minute limit collision | Self reported provider economics | No defect confirmation to seek |
| 14 | F21 Gemma reasoning floor | Self reported Portal finding | Portal surface decision |
| 15 | F22 Portal failure shapes | Self reported integration finding | Portal API distinction decision |
| 16 | F6 memory write confirmation discoverability | Self reported documentation proposal | Documentation decision only |
| 17 | F10 timeout defaults | Self reported, values probed | Doctor and documentation decision |
| 18 | F11 cwd anchored config | Self reported | Config design decision |
| 19 | F13 repeated batch guard | Self reported | Threshold design decision |
| 20 | F12 label vocabulary drift | Model observation, not SDK defect | No upstream confirmation to seek |
| 21 | F15 provider economics switch | Historical | No action |
| 22 | F14 smaller observations | Historical | No action |

## Exact draft for issue 1275, approval required

Before sending, verify the live state of docs PR 1282 and the accepted
scope. Do not offer docs only and CLI guidance as if both were accepted.

> Thanks for narrowing this. The broad list invisibility claim remains
> withdrawn: the repository qualified list exposes the pending skill on
> 0.1.27. For the remaining guidance gap, is the accepted scope the
> docs change already prepared in PR 1282, or do you also want the
> additive CLI hints: ingest next steps, an empty list hint, and a
> versionless NOT_FOUND details hint, with error code and message
> unchanged and no existence disclosure? I will follow the one scope
> you choose and will not pursue both.

Prepared local evidence: `scripts/f2_pending_skill_repro.py`,
`docs/F2_PATCH_PACK.md`, `docs/f2_skill_guidance.patch`,
`repositter/skill_guidance.py`, and `tests/test_skill_guidance.py`.

## Exact draft for issue 1230, approval required

> On the narrowed evidence already posted, with request bodies not
> retained, no reconstruction and no paid rerun, what is the smallest
> scope you accept for investigation or fix: stripping or neutralising
> agent instruction tool names in SDK internal structured decision
> calls, changing the internal submit output contract, provider side
> handling, or no change? Which of the two schema shapes, if either,
> do you consider established, and what additional redacted evidence
> would help without bodies or a rerun?

This draft does not ask the maintainer to confirm that every earlier
HTTP 400 had the same cause. That share remains unknown.

## Exact draft for issue 1280, approval required

> Do you accept a documentation only change to the memory.write key
> description stating that a key outside the normalized form is
> canonicalized before storage, the stored key is returned in data.key,
> and data.key is the key matching logic should use? No behaviour
> change is proposed.

The return of `data.key` on 0.1.27 already closes half of the original
finding and must be credited in any public summary.

## Exact draft for issue 1281, approval required

> Do you accept adding finish reason, tool call count, output byte
> count and empty recovery flag to the LLM call and response events,
> with no bodies, and aggregating run stats by the existing call
> purpose field so internal and agent visible calls can be separated
> without an external relay log? If only part is accepted, which
> fields and which emit sites are the smallest scope?

The narrowed claim is producer shape, not a general claim that telemetry
omits content. The policy already preserves structural fields.

## Exact F1 issue draft, duplicate search and approval required

Title: Bracketed IPv6 entry in NO_PROXY breaks provider calls with an
error that names a port, not the variable

> Summary. With NO_PROXY set to localhost,127.0.0.1,[::1], provider
> client construction fails before any request is sent. The error is
> Invalid port ':1]' from httpx. It names neither NO_PROXY nor the
> bracketed entry, and curl accepts the same environment, so the
> failure reads as a provider configuration fault.
>
> Reproduction. On openminion 0.1.27, constructing the provider HTTP
> client with trust_env enabled under that NO_PROXY value raises
> InvalidURL with that message. No network send is needed. Removing
> bracketed entries fixes it.
>
> Expected. Either the bracketed entry is accepted, or the error names
> the proxy environment and the entry shape that caused it.
>
> Suggested fix. Translate client construction failure in the provider
> transport into an error naming the proxy environment and bracketed
> IPv6 entries as the likely cause, without mutating the environment.
> A doctor check would help as a second step. Happy to send a focused
> patch once you confirm the smallest accepted scope.

Local closure in this sprint: `repositter/proxy_env.py` removes only
bracketed entries and preserves other operator supplied bypass entries.
That is a RepoSitter guard, not upstream confirmation.

## F16 design guidance draft, approval required

> Should SDK run success guidance require an effect check, such as tool
> call count or store read back, before a stage is reported successful
> when the brain returns waiting user with zero tool calls? RepoSitter
> caught that shape live and now treats store read back as the verdict.
> I am asking about guidance and success semantics, not claiming a
> specific internal defect.

## What local work cannot honestly close

Local preparation cannot create maintainer confirmation, merge a patch,
verify a release, or turn engagement into endorsement. The recoverable
local points are evidence quality, exact decision asks, patch readiness,
status accuracy and removing stale surfaces that weaken trust. The
external points remain with the maintainer.
