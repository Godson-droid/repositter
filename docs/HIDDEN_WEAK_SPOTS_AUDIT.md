# Hidden weak spots audit, 17 December 2026

Audit run beside the v3 preregistration. Every item states whether it
is fixed in code, bounded, or external. Nothing here manufactures
evidence.

## Feature recall 45.0 percent

All 10 docs predicted feature misses in v2 are Docs titled
vercel/next.js issues labelled improvement. Their bodies mostly ask
for documentation text to be corrected or completed, so the remedy
rubric calls them docs while the maintainer taxonomy calls them
improvement. V3 boundary adjudication with enhancement semantics tests
this without a repository specific rule. Result and decision rule are
in docs/BENCHMARK_V3_PREREGISTRATION.md and docs/BENCHMARK.md. If v3
fails its rule, the weak spot stays open and stated.

## Docs recall 56.7 percent

The symmetric miss: 6 docs truth rows predicted feature, 6 predicted
bug. Several carry a documentation label on capability or broken
behaviour requests in other repositories. V3 adjudicates the boundary
in both directions for this reason, and its decision rule fails if
docs recall drops below 50 percent. Docs recall is not traded away
silently for feature recall.

## Benchmark latency p95 23.327 seconds

Tail drivers are retry waits and serial adjudication. V3 caps retry
waits shorter, bounds per call timeout, and gives the adjudicator a
smaller output token cap. Latency is reported from the v3 proof as
measured, including any tradeoff from extra boundary adjudication.

## Portal Gemma latency 17 to 64 seconds

Recorded Portal quorum votes took 17.050 to 64.292 seconds per item,
against Gemini and Groq votes in low single digit seconds. Quorum wall
clock is the slowest router, so chat classify inherits Portal latency.
Fix in code: quorum_classify deadline mode. Routers still run
concurrently, a vote past the deadline is recorded as a deadline
exceeded failure with dissent preserved among answered votes, and
agreement is stated from answered votes only. No deadline keeps the
original wait for all behaviour, so recorded proof stays reproducible.
Portal max_tokens stays floored at 512 from finding F21; lowering it
returns empty reasoning, so token budget is not the latency lever.

## Community pull request 224 review

External. Open, mergeable, no reviews, code owner block, 162 open pull
requests field wide when checked, no Hackathon 5 merge found. Route
already fixed in docs/PR_REVIEW_ROUTE.md: preclose read on 18 December
evening, one final comment, one organiser message only if Q and A is
still unanswered, then stop. Repeating mentions earlier would read as
spam. Submission stands complete without the merge because BUIDL 51339
links the pull request, repo, dashboard, JUDGE and video.

## Question category unmeasured

Expanded 90 has zero question support, so no question accuracy is
claimed anywhere. The quorum polling item split question against
feature with dissent preserved, which is recorded behaviour, not a
benchmark score.

## Local surface lag

Local DEMO, JUDGE and buidl files still carried the previous video
link while the published surfaces carry the gap video. Bundle overlay
must merge, not blind replace, and the verifier current video check
must name the published gap video so a stale link fails loudly.

## V4 taxonomy profile update, 17 December 2026

Feature recall: fixed on the frozen set by learning repo taxonomy
from disjoint maintainer history, not benchmark labels. Full sample
profile mixed eras and fired zero promotions, published. Recent 25
labelled Docs titled profile: vercel/next.js 24 feature 1 bug,
feature rate 0.96 Wilson lower 0.8046, promotion fired on all 10
docs predicted feature misses, all helped, none hurt. Frozen
accuracy 70.0 to 81.1 percent, feature recall 45.0 to 95.0 percent,
docs recall unchanged 56.7 percent, docs precision 1.0. Amendment
was informed by profile data, so frozen is exploratory; fresh
holdout in fastapi/fastapi, encode/httpx, sveltejs/svelte and
vuejs/core is the confirmatory test in docs/BENCHMARK.md.
Docs recall 56.7 percent remains open: docs truth misses are
capability or bug shaped requests carrying documentation labels in
pytest, flask and requests, whose Docs titled profiles are too
small to promote on, so no honest promotion fires there.
Latency: promotion is a cached profile lookup with no model call,
measured per row in the proof; base ensemble p95 23.327 seconds
and Portal deadline mode are unchanged.
Question: frozen support still zero; holdout question support is
reported from the holdout proof, not assumed.
Portal: deadline mode bounds the 17 to 64 second legs, recorded
never dropped; profile promotion adds no Portal call.
Pull request 224 review and hidden rival builds remain external:
no code change can merge the pull request or enumerate under
review builds, route and limits stay in docs/PR_REVIEW_ROUTE.md.
Holdout result: 33 items, base and v4 both 48.5 percent, zero
promotions, question recall 20.0 percent and docs recall 40.0
percent on unseen repositories, four rate limit errors counted
wrong. Question is now measured and weak; docs remains weak.
Neither is claimed fixed. Feature recall on holdout is 80.0
percent and frozen feature recall is 95.0 percent after taxonomy
promotion. Vuejs/core yielded zero unambiguous rows under the
existing label map, an enumeration limit stated in the proof.

## V6 symptom question update, 17 December 2026

Question recall 9.5 percent is not fixed. V6 preregistered symptom
stated maintainer question taxonomy profiles from larger disjoint
history (1000 updated plus 1000 created closed issues per
repository after the GitHub 1000 result pagination cap) and a
symptom uncertainty adjudication gate, fresh holdout 56 issues in
eight new repositories, two yielding zero rows under the label
map. Profiles showed symptom stated history is bug dominated
(celery uncertainty surface 49 bug of 51), four promotions fired, one helped and three hurt, and free tier caps across Gemini, Groq both
models and OpenRouter free routes left the later completion pass at
33 of 56 rows completed, 23 errors counted wrong, accuracy 35.7
percent and question recall 8.3 percent on that proof. Published as infrastructure blocked negative in
docs/BENCHMARK.md; rerun resumes error rows only. Docs recall
61.5 percent and latency mean 5.957s p95 15.71s from the completed
v5 holdout stand. No gate tuning on holdout titles was done.
