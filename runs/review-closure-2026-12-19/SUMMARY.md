# Review closure 2026-12-19

Offline work only. Nothing published. No provider keys used, no
fresh holdout run.

## 1. Question recall cause and guard

Recorded v7: base question recall 26.7 percent (8 of 30), primary
43.3 percent (13 of 30), secondary 73.3 percent (22 of 30), ten
promotions, five helped and five hurt.

Cause, from row level inspection of proof-v7 and every labelled
set on disk:

- Most maintainer question items have no interrogative surface.
  They are symptom statements the repository routed as questions,
  so text intent alone cannot recover them. Of 78 missed question
  items pooled, only 7 carried explicit uncertainty markers.
- The secondary proposal is broad: 228 proposals pooled, 73 true
  question, 32 percent precision. The promotion gate, not the
  proposal, protects accuracy, which is why secondary recall
  73.3 percent never converted to primary recall.
- Promotion starved outside one repository: in v7 only the ruff
  profile met the cell and prior thresholds. Other profiles were
  tiny, or their disjoint history held no question labels at all.
- The v7 prior branch bypassed the cell plurality guard, so a
  docs majority cell promoted five docs items to question. Fixed
  in taxonomy.promote_v7: a docs plurality cell can no longer be
  overridden on repo prior alone. Bug majority symptom cells stay
  promotable, since question is the routing alternative there and
  maintainer correction learning must be able to flip them.
- Route A in the v10 classifier fired on body only explicit
  uncertainty, mostly issue template boilerplate, 12 of 32
  precision pooled.

Guard implemented in repositter/v10_classifier.py, legacy routes
reproducible with intent_guard=False:

- QST and bracketed question title markers recognised.
- Route A now needs an interrogative title or repo question
  evidence (cell history, or prior at least 5 percent).
- Route C: repo question prior at least 10 percent in disjoint
  history plus the secondary proposal with its change, spec and
  docs vetoes intact.

Offline rescore, question_guard_eval.py, existing labelled sets
only (v4 to v11 plus expanded90, 530 rows, 126 question):

- Legacy v10: accuracy 51.51 percent (273 of 530), question
  recall 38.10 percent (48 of 126), question false positives 47.
- Intent guard: accuracy 53.40 percent (283 of 530), question
  recall 39.68 percent (50 of 126), false positives 36.
- v7 set rescored: question recall 53.33 to 60.00 percent
  (16 to 18 of 30), accuracy 57.41 to 61.11 percent.

Limit: these sets informed the guard design. The pooled gain is
in sample mechanism evidence, not a fresh generalisation claim.
No fresh holdout was possible offline without new maintainer
labelled repositories, and none is claimed.

## 2. Silent no op guard

Write paths now verify read-back and fail loudly:

- Record stage: content aware store read-back. A report counts
  only with a matching category record or a fresh record since
  the pre-stage snapshot, so a stale wrong category record cannot
  mask a silent refusal. No reports, unreadable store, and
  shortfall after two attempts all return ok False with the
  missing items named.
- Approved label write: label absent on issue read-back is ok
  False however the resumed run ended; read-back failure is ok
  False with the error named. The second policy prompt is still
  never answered.
- Write tool: add_label verifies the label in the returned label
  list; post_comment verifies a comment id or url. Empty payloads
  return a stated error, never applied or posted.

Proof: silent_noop_proof.py, silent-noop-proof.json, all four
scenarios caught, no network.

## 3. Inline secret warning

- config/agents.example.json: inline api_key placeholder removed
  from all three providers; api_key_env only.
- scripts/judge_setup.py merge_config strips any inherited inline
  api_key from template and non-template providers, and warns
  before doctor when the provider env key is not exported.
- repositter/relay.py docstring updated: env key only, incoming
  Authorization header discarded, relay attaches the credential.
- Doctor verified in .venv on a stripped copy of the generated
  config: with the provider key exported, doctor ok 23 warn 3
  fail 0 and security.secrets.redaction_posture OK. With no env
  key, doctor fails the provider key check loudly while the
  redaction posture stays OK. api_key_env suffices.
- web/src/data.json doctor warn labelled historical snapshot and
  fixed, with the verification above; snapshot counts unchanged.
