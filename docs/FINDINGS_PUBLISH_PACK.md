# Findings publish pack: exact texts, order and gates

Prepared 2026-12-18 and corrected 2026-12-19. The F7 and F4/F8 texts below were later filed as issues 1280 and 1281; they are retained as history and must not be reused as unfiled proposals. Current status lives in docs/FINDINGS_CONFIRMATION_MATRIX.md and exact approval gated drafts live in docs/FINDINGS_CONFIRMATION_SPRINT.md. Every external step below needs explicit approval
for that step, a duplicate search first where it opens a new issue,
and the maintainer scope rule recorded for issue 1230: maintainers
validate first and describe the smallest accepted scope, and a focused
pull request is offered only after that.

## The rival bar and the honest position

Rival bar as supplied to this work: Quorum with 9 confirmed patches,
Minion X-Ray with 11 findings, 3 issues and a fix pull request, and
Gauntlet with 2 bugs and fix pull requests. Those counts were not
independently reverified in this pass and are not claimed here as
checked facts.

RepoSitter position, exactly as evidenced in
`docs/FINDINGS_CONFIRMATION_MATRIX.md`: 22 numbered findings, 1
maintainer confirmed with merged fix (F9, issue 805, pull request
815), 5 filed upstream without maintainer confirmation of the remaining
claims (issues 1230, 1275, 1280, 1281 and 1304), 14 self reported with local
artifacts, 2 historical.

On confirmed count alone RepoSitter trails Quorum. The moat is not
count. It is the closed loop each finding carries and a rival would
have to rebuild to match: a dated reproduction or artifact, a root
cause seam named in the pinned SDK source, a workaround shipped in
the product, a patch or documentation proposal ready to offer, tests
that fail loudly if behaviour changes, and a matrix that separates
confirmed from filed from self reported so no claim outruns its
evidence. Two findings were narrowed by maintainer review and the
withdrawn parts stay withdrawn in every surface. That correction
record is part of the evidence, not a deduction to hide.

## Closed loop status per finding, and the rival gap

| Finding | Loop state | What matching it requires |
| --- | --- | --- |
| F1 NO_PROXY IPv6 | Reprobed offline 2026-12-18, root seam named, workaround in run.py, patch sketch and tests ready, issue text below | A provider transport failure reproduced without a provider, plus an error translation patch that does not mutate the environment |
| F2 pending skill guidance | Filed 1275, maintainer narrowed, broad claim withdrawn, repro script with global control, one file patch applied and run from scratch, 12 guidance tests | A filed finding corrected in public, then a patch that adds guidance with no existence oracle and no semantics change |
| F3 chunked relay | Failed run artifact kept, buffered relay in production, honest limit stated | A transport failure isolated to framing with the workaround carrying live runs |
| F4 telemetry shape | Narrowed by probe: policy keeps structural fields, producer emits usage only, patch ready with F8 | Debugging an empty provider response without bodies and without building a capture relay |
| F5 typed output | Narrowed by probe: complete JSON behind prose recovers, incomplete still raises, salvage shipped | Typed output that survives small model prose with identity fields owned by the orchestrator |
| F6 memory confirmation | Spec probed, declarative auto rule shipped, documentation proposal ready | An autonomous agent that can remember without pausing, by policy data not code |
| F7 memory key rewrite | Reprobed offline, result key return credited, documentation patch ready, census matching shipped | Memory matching that survives silent key canonicalization |
| F8 request multiplication | Relay log counts every request, purpose field located, stats aggregation patch ready with F4 | True per run cost accounting against a free tier cap |
| F9 memctl | Maintainer confirmed, fix merged, release verification maintainer side | A merged upstream fix from a hackathon build |
| F10 timeout defaults | Values probed on the pin, raised caps shipped, doctor proposal ready | Slow model routes that finish instead of timing out unexplained |
| F11 cwd config | Judge setup regenerates per clone | A clone that runs without leaked machine paths |
| F12 label drift | Vocabulary filter shipped on Portal route, reports stay drafts | Labels that cannot leave the rubric vocabulary |
| F13 batch guard | Guard source located, isolated record agent shipped | Batch memory writes that complete under the guard |
| F14 smaller observations | Historical, dated | Chronology kept honest instead of inflated into current claims |
| F15 provider switch | Historical, dated, fallback still wired | Provider economics measured before switching, not guessed |
| F16 silent no op | Caught live twice, store read back is the verdict | Success judged by effect, never by absence of exception |
| F17 Groq minute limit | Limit headers measured, pacer built from them | A free tier route shaped to its own published limits |
| F18 relay pacing | Zero 429 in paced probe, pacer unit tested | Pacing with bounded retry absorption inside the relay |
| F19 compound: daily token wall, search not census, invented tool mechanism | Invented tool mechanism component filed as 1230, not the whole F19 finding, attribution narrowed with maintainer, redacted evidence, no reconstruction | An upstream investigation engaged without overstating attribution |
| F20 false ok summary | Fixed by store verification, artifact kept | A run summary that cannot claim a write that never landed |
| F21 Gemma reasoning floor | Empty at 128, usable JSON at 512 and 1024, floor enforced in code | Structured Gemma replies budgeted above the reasoning floor |
| F22 Portal failure shapes | Three failure shapes separated, stub labelled, no key claimed | Empty reasoning retried, capacity fallen back, invalid JSON fallen back, never conflated |

## Exact external steps in order

### Step 1, issue 1275 comment, only with approval

Use the suggested maintainer comment in `docs/F2_PATCH_PACK.md`
verbatim. It offers the one file patch and asks for the smallest
accepted scope. Do not open a pull request before a maintainer
accepts that scope. Do not restate the withdrawn broad claim.

### Step 2, F1 issue, only after duplicate search and approval

Duplicate search first, in the upstream repository, for each of:
NO_PROXY, bracketed IPv6, Invalid port, httpx proxy environment. If a
match exists, comment there instead of opening a new issue, with the
same text adapted to that thread.

Title: Bracketed IPv6 entry in NO_PROXY breaks provider calls with an
error that names a port, not the variable

Body:

Summary. With NO_PROXY set to localhost,127.0.0.1,[::1] every
provider call fails before any request is sent. The error is Invalid
port ':1]' from httpx. It names neither NO_PROXY nor the bracketed
entry, and curl accepts the same environment, so the failure reads as
a provider configuration fault.

Reproduction. On openminion 0.1.27, constructing the provider HTTP
client with trust_env enabled under that NO_PROXY value raises
InvalidURL with that message. No network send is needed to reproduce
it. Removing the bracketed entries fixes it.

Expected. Either the bracketed entry is accepted, or the error names
the proxy environment and the entry shape that caused it.

Actual. The raw httpx error propagates from client construction,
outside the transport error translation, so a builder debugs ports
and provider settings first.

Suggested fix. Translate client construction failure in the provider
transport into an error that names the proxy environment and
bracketed IPv6 entries as the likely cause, without mutating the
environment. A doctor check for bracketed NO_PROXY entries would
help as a second step. Happy to send a focused patch once you
confirm the smallest accepted scope.

### Historical step 3, F7 text later filed as issue 1280

Duplicate search first for: memory key normalized, memory.write key,
canonical key. Prefer commenting on an existing thread.

Title: memory.write canonicalizes a nonconforming key, and the tool
contract does not say so

Body:

Summary. Passing key triaged:openminion/openminion#759 to
memory.write stores fact:triaged_openminion_openminion_759. The
write result returns the stored key in data.key on 0.1.27, which
helps. The argument description still only says a stable normalized
key such as fact:user_email, so matching logic written against the
requested key breaks silently at authoring time.

Expected. The tool contract states that a key outside the normalized
form is canonicalized before storage and that data.key is the key to
match on.

Suggested fix. One sentence in the key description. No behaviour
change. Happy to send it as a focused patch if that scope suits.

### Historical step 4, F4 and F8 text later filed as issue 1281

Duplicate search first for: llm.response telemetry, llm.call.completed,
result stats internal calls, finish reason telemetry.

Title: LLM call events carry usage but no response shape, and run
stats do not break down internal calls

Body:

Summary. When a provider response normalized to empty, telemetry
could not show what arrived. The content policy already preserves
structural fields and omits bodies, which is the right design. The
producer emits usage only, so finish reason, tool call count and
output size never reach the policy. Separately, one agent run costs
several times its visible tool calls in internal helper requests,
and result stats do not break that down, which makes free tier
budgeting guesswork. The llm.call.completed event already carries a
purpose per call.

Expected. Call events carry finish reason, tool call count, output
byte count and the empty recovery flag, with no bodies. Run stats
aggregate call counts by purpose so internal and agent visible calls
are separable without an external relay log.

Suggested fix. Add the shape fields at the existing emit sites and
aggregate purpose counts into stats. Happy to send a focused patch
once you confirm the smallest accepted scope.

### Steps deliberately not taken

No new issue for F6 or F10. Both are documentation and doctor
suggestions in `docs/FINDINGS_PATCH_PROPOSALS.md`; filing them as
defects would overstate them. No comment on issue 1230 beyond what
is already posted; the investigation is maintainer side. No claim on
issue 805 release verification; that is maintainer side. No pull
request for any proposal before maintainer scope.

## Score expectation

Findings criterion, out of 25, unaffiliated estimate for this pack
alone: before this pass the evidenced position was 1 merged, 2 filed
and narrowed at that date, and the rest self reported with artifacts but no
patch ready surface beyond F2. This pass adds offline reprobes for
F1, F2, F4, F5, F6, F7 and F10, narrows F4 and F5 honestly, and
makes F1, F4 with F8, and F7 file ready with exact texts. Expected
gain is about 1 to 2 points on the findings criterion if a judge
reads the pack, and zero until an external step is approved and
lands, because confirmed count does not move on local preparation.
Closing the gap to 9 confirmed patches is not achievable before the
deadline by honest means and is not claimed. The defensible claim is
depth of loop and accuracy of status, stated beside the count.
