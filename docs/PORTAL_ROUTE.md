# Portal route

RepoSitter classification can route to Cortensor Portal Gemma (`gemma4`) via `POST /v1/chat/completions` (see `repositter/portal.py` and JUDGE.md). Use `max_tokens >= 512`: reasoning consumes low budgets (128 returned empty content, `finish_reason=length`).

Proof (2026-12-16, Portal playground, key not stored or shared):

- Pipeline item: memctl standard-layout FileNotFoundError issue
- Model: `gemma4`, `max_tokens: 512`
- HTTP 200, request `chatcmpl-14`
- Output: `{"label":"bug","confidence":0.95,"reason":"The issue describes a runtime failure"}`
- Archive: `runs/portal-route-2026-12-16/proof.json` (`key_stored: false`)

Earlier usable proof: `chatcmpl-264` (512) and `chatcmpl-607` (1024). Full pipeline also runs via Groq `openai/gpt-oss-120b`; Portal is the documented Gemma route, not a claim of Portal-only production traffic.
