# Benchmark v3 preregistration, written before the v3 run

Date: 17 December 2026. Written and frozen before any v3 classification
call. One shot over the full frozen expanded 90 set, same provider and
model as v1 and v2 (Gemini gemini-3.5-flash-lite), labels stripped,
errors counted wrong, no rows dropped, checkpoint resume never
reclassifies a completed row. The result is published whatever it
shows, including if it is worse. No tuning after seeing v3 numbers; a
further change would need a v4 preregistration.

Stated plainly: v1 and v2 misses were inspected before writing v3, so
this is not an untouched holdout claim. The same frozen 90 set is
reused because changing the set after a weak score would be worse.

## Audit that motivates v3, including hidden weak spots

Feature recall v2 is 45.0 percent (9 of 20). All 10 docs predicted
feature misses are vercel/next.js issues with a Docs title and the
maintainer label improvement, mapped to feature in the dataset. Their
bodies mostly ask for documentation text to be corrected, completed or
clarified, which is why the capability remedy rubric calls them docs.
Symmetrically, docs recall v2 is only 56.7 percent (17 of 30): 6 docs
truth rows were predicted feature and 6 bug, several of them capability
requests carrying a documentation label in other repositories. So the
boundary is not one sided. Maintainer taxonomies differ by repository:
enhancement and improvement labels cover improving an existing surface,
including documentation and examples, while documentation labels in
other repositories sometimes cover capability work. A remedy only
rubric cannot see that taxonomy axis. V3 tests whether naming the
enhancement axis in boundary adjudication helps, without any
repository specific rule. No rule in v3 mentions a repository name,
because fitting the one repository that supplies the misses would game
the frozen set instead of fixing triage.

Other weak spots audited at the same time:

- Latency v2 mean 5.500s, p50 3.798s, p95 23.327s. The tail is retry
  waits and serial adjudication, not model time alone.
- Portal Gemma quorum votes recorded 17 to 64 seconds per item in the
  browser run. Quorum wall clock is the slowest router, so a slow
  Portal leg dominates chat classify latency.
- Community pull request 224 review is still maintainer side. That is
  a route limit, not a code fix; docs/PR_REVIEW_ROUTE.md already holds
  the remaining route and it is not repeated here.

## The v3 change, fixed in advance

1. Boundary adjudication both directions. Under v2, adjudication fired
   on signal disagreement, plus a docs vote with feature signals close
   behind. Under v3, any primary vote of docs or feature where the
   other boundary category has any deterministic signal, or where the
   primary vote and signal category are the docs feature pair in either
   order, goes to the adjudicator. Bug and question votes keep the v2
   disagreement rule, so bug recall is not put at risk by extra
   adjudication.
2. Enhancement semantics in the adjudicator only. The primary rubric
   stays the v2 capability remedy tree. The adjudicator additionally
   weighs the maintainer taxonomy axis: feature includes enhancement
   or improvement of an existing surface, capability, option, example,
   configuration or documentation surface, when the closing change
   updates that surface; docs is correcting, clarifying or explaining
   existing text where accuracy of the text itself is the whole
   remedy. A Docs title is filing location, not remedy, and not
   taxonomy either. The adjudicator must still choose one category.
3. Latency budget. Adjudicator calls use a smaller output token cap
   than primary calls, retry waits are capped shorter than v2, and the
   per call timeout is bounded. These change waiting, not categories,
   and are recorded so latency comparison stays honest.
4. Quorum deadline mode, product side. quorum_classify gains an
   optional deadline: routers still run concurrently, votes arriving
   after the deadline are recorded as deadline exceeded failures with
   dissent preserved among answered votes, and agreement is stated
   from answered votes only. Default behaviour with no deadline is
   unchanged, so recorded quorum proof stays reproducible. This bounds
   chat classify wall clock when a Portal leg runs 17 to 64 seconds,
   without simulating or dropping the slow vote silently.

## Decision rule, fixed in advance

V3 becomes the default rubric only if all three hold on expanded 90:
accuracy at least v2 70.0 percent, feature recall above v2 45.0
percent, and docs recall at least 50 percent. If any fails, v2 stays
default, v3 is published as a negative or mixed result in
docs/BENCHMARK.md with its proof file beside v1 and v2, and the weak
spot stays stated as open. Latency is reported either way; a feature
gain bought with a worse p95 than v2 is stated as a tradeoff, not a
clean win.

Proof: runs/benchmark/proof-expanded90-v3.json. V1 and v2 proof files
stay untouched.
