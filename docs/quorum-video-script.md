# Quorum and chat video script

Voice 3, dynamic screen recording, burned captions. Numbers from
runs/quorum-chat/proof.json at record time; do not narrate a Portal
vote unless CORTENSOR_API_KEY was set for the recorded run.

1. Dashboard quorum panel: four recorded items. Three unanimous
   between Gemini and Groq. Item one kept its Gemini HTTP 503 in the
   proof and still answered bug through Groq in 3.310 seconds.
2. Open the docs item: Gemini docs in 7.313 seconds, Groq docs in
   2.207 seconds, consensus docs, dissent preserved when it happens.
3. Maintainer chat: ask why docs won, then benchmark, then apply the
   label. Show grounded answers and the gate refusal: chat explains
   the held write, it never executes it.
4. Endpoint: POST /quorum and POST /chat beside POST /classify.
   Portal Gemma joins the quorum when the key is set, max_tokens
   floored at 512 from finding F21.
5. Close on proof: 80 tests, benchmark 90 issues at 68.9 percent,
   22 findings, upstream issues 805 and 1230.
