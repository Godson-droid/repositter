# Quorum, chat depth, benchmark v2 and v3 video script

Voice 3, dynamic screen recording, burned captions. Numbers from
runs/quorum-chat/proof.json, runs/benchmark/proof-expanded90-v2.json
and runs/benchmark/proof-expanded90-v3.json at record time. Portal
quorum votes recorded in the browser run: bug, docs, feature and
question, key revoked after, latency 17 to 64 seconds stated.

1. Dashboard quorum panel: four recorded items with Portal, Gemini
   and Groq votes, dissent preserved on the polling item, per router
   latency shown. Quorum deadline mode bounds a slow Portal leg and
   records it as deadline exceeded, never dropped silently.
2. Maintainer chat depth, live endpoint: classify two issues, then
   ask compare the verdicts, who dissented, and what label is held.
   Record a correction, actually it is a feature, and show the chat
   recording it in conversation while refusing to apply any label:
   chat explains the held write, it never executes it.
3. Benchmark v2: preregistered capability remedy rubric, fixed before
   the run. 90 labelled issues, 70.0 percent against a 52.2 percent
   keyword baseline, up from v1 68.9 percent. Feature recall rose
   40.0 to 45.0 percent and stays the published weak spot. V3 boundary
   adjudication was preregistered, run over the same frozen 90 and
   published as a negative result at 68.9 percent with feature recall
   unchanged, so v2 rubric stays base with v4 taxonomy promotion default. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent, docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. Secondary category capture records
   the docs enhancement boundary for maintainer approval; it is not
   claimed as benchmark recall.
4. Endpoint: POST /quorum and POST /chat beside POST /classify.
   Portal Gemma joins the quorum when the key is set, max_tokens
   floored at 512 from finding F21.
5. Close on proof: 93 tests, benchmark 90 issues at 70.0 percent v2
   with v3 negative published, 22 findings, upstream issues 805 and
   1230 with maintainer narrowing accepted.
