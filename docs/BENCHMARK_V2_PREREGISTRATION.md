# Benchmark v2 preregistration, written before the v2 run

Date: 17 December 2026. Written and frozen before any v2 classification
call. One shot: the v2 rubric below is run once over the full frozen
expanded 90 set, and the result is published whatever it shows. No
rubric tuning after seeing v2 numbers; a further change would need a
new preregistration and would be labelled v3.

## Why v2 exists

V1 feature recall is 40.0 percent expanded (8 of 20), the published
weak spot. Inspecting v1 misses is allowed analysis, so this is stated
plainly: v2 is not an untouched holdout result. The same frozen 90 set
is reused because it is the only labelled set with a frozen manifest,
and changing the set after a weak score would be worse. The claim v2
can support is narrow: a principled rubric change, fixed in advance,
measured on the full frozen set with every row counted.

## The principled change: capability remedy test

V1 applied docs first: if documentation could remedy it, docs won, and
a Docs title was strong evidence. That systematically loses feature
issues filed under a Docs title whose closing change is code, config or
behaviour. V2 replaces order with a remedy decision tree, which is how
maintainers actually label:

1. Bug: existing promised behaviour is reproducibly wrong against its
   specification, and restoring the promised behaviour closes it.
   Documentation itself being wrong is not a bug.
2. Feature: closing requires a new or changed capability, option,
   configuration, support, API surface, default, deprecation or
   performance work, even when the title says Docs, even when phrased
   as a question or a limitation. A Docs title shows where the reporter
   filed it, not what remedy closes it.
3. Docs: the remedy is text only. Correct, clarify or add
   documentation, an example or a guide, endorse a resource, or explain
   supported behaviour. No code or behaviour change is requested.
4. Question: explanation only, no change of any kind requested.

Deterministic signals gain general capability verbs (allow, enable,
option, expose, introduce, implement, ability to, opt in, flag) as
feature evidence, versioned so v1 signals stay reproducible. The
ensemble also adjudicates the docs feature boundary: a docs model vote
with feature signal score within 2 of the docs score goes to the
adjudicator instead of being accepted silently.

## Run protocol, fixed in advance

Same frozen expanded 90 dataset and frozen 36 manifest, labels
stripped, errors counted wrong, no rows dropped, checkpoint resume
never reclassifies a completed row. Same provider and model as the v1
expanded run, Gemini gemini-3.5-flash-lite, so the rubric is the only
changed variable. Proof: runs/benchmark/proof-expanded90-v2.json.
V1 proof files stay untouched beside it.

## Decision rule, fixed in advance

V2 becomes the default rubric only if expanded accuracy does not fall
below v1 70.0 percent and feature recall rises above v1 40.0 percent.
If either fails, v1 stays default, v2 is published as a negative
result, and the weak spot stays stated as open. Docs recall is
reported either way; a feature gain bought by collapsing docs recall
below 50 percent expanded also fails the rule.
