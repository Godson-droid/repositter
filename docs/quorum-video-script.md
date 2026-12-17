# Quorum, chat depth and benchmark v2 video script

Voice 3, dynamic screen recording, burned captions. Numbers from
runs/quorum-chat/proof.json and runs/benchmark/proof-expanded90-v2.json
at record time; do not narrate a Portal vote unless the Portal quorum
proof in docs/PORTAL_QUORUM_PLAN.md has actually run with a key.

1. Dashboard quorum panel: four recorded items. Three unanimous
   between Gemini and Groq. Item one kept its Gemini HTTP 503 in the
   proof and still answered bug through Groq in 3.310 seconds.
2. Maintainer chat depth, live endpoint: classify two issues, then
   ask compare the verdicts, who dissented, and what label is held.
   Record a correction, actually it is a feature, and show the chat
   recording it in conversation while refusing to apply any label:
   chat explains the held write, it never executes it.
3. Benchmark v2: preregistered capability remedy rubric, fixed before
   the run. 90 labelled issues, 70.0 percent against a 52.2 percent
   keyword baseline, up from v1 70.0 percent. Feature recall rose
   40.0 to 45.0 percent and stays the published weak spot, with the
   remaining Docs titled misses inspectable row by row.
4. Endpoint: POST /quorum and POST /chat beside POST /classify.
   Portal Gemma joins the quorum when the key is set, max_tokens
   floored at 512 from finding F21. The Portal vote proof script
   refuses to run without a key; no vote is simulated.
5. Close on proof: 87 tests, benchmark 90 issues at 70.0 percent,
   22 findings, upstream issues 805 and 1230 with maintainer
   narrowing accepted.
