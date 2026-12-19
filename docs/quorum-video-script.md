# Quorum, chat depth, benchmark v2 to v6 video script

Voice 3, dynamic screen recording, burned captions. Numbers from
runs/quorum-chat/proof.json, runs/benchmark/proof-expanded90-v2.json
runs/benchmark/proof-expanded90-v3.json, runs/benchmark/proof-v4.json runs/benchmark/proof-v5.json and runs/benchmark/proof-v6.json at record time. Portal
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
   unchanged, so v2 rubric stays base with v4 taxonomy promotion default. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent, docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands. V6 symptom stated maintainer question, preregistered before any v6 fetch, learned larger disjoint symptom taxonomy profiles from 2000 recent closed issues per repository and ran a fresh holdout of 56 issues in new repositories. Profiles showed symptom stated history is bug dominated, four promotions fired, one helped and three hurt, and free tier caps across Gemini, Groq and OpenRouter left the later completion pass at 33 of 56 rows completed with 23 errors counted wrong, accuracy 35.7 percent and question recall 8.3 percent on that proof. V6 is an infrastructure blocked negative result, question recall 9.5 percent from v5 is not fixed, docs 61.5 percent and latency improvement from v5 stand, prior default stands, rerun resumes error rows only. Secondary category capture records
   the docs enhancement boundary for maintainer approval; it is not
   claimed as benchmark recall.
4. Endpoint: POST /quorum and POST /chat beside POST /classify.
   Portal Gemma joins the quorum when the key is set, max_tokens
   floored at 512 from finding F21.
5. Close on proof: 614 tests, benchmark 90 issues at 70.0 percent v2
   with v3 negative, v5 mixed negative and v6 infrastructure blocked
   negative published, docs recall 61.5 percent and question recall
   9.5 percent on the larger fresh holdout stated plainly, 22 findings, upstream issues 805 and
   1230 with maintainer narrowing accepted.
