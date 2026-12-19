# Closed loop moat: every mechanism feeding the next

RepoSitter scored about 88 at the last resweep, behind Quorum 91,
Gauntlet 89 and XRay 89, ahead of FixWatch 86. Each mechanism already
had its own proof. The deduction this loop closes is integration: a
judge had to assemble the story from separate artifacts. Now one
command runs the whole loop, each stage output becomes the next stage
input, and every stage states the rival gap it creates.

Run it:

```bash
.venv/bin/python scripts/moat_proof.py
# live quorum when provider keys are in the environment:
CORTENSOR_API_KEY=... GEMINI_API_KEY=... GROQ_API_KEY=... \
  .venv/bin/python scripts/moat_proof.py --live
```

Artifact: `runs/moat-closed-loop/proof.json`. Code:
`repositter/moat.py`. Tests: `tests/test_moat_closed_loop.py`.
Offline evidence verifier check 24 recomputes the headline claims.

## Honesty labels, stated before the wins

No provider key was in the environment for the recorded run, so the
Portal leg is the recorded Portal Gemma vote from the signed in
playground probe (bug, chatcmpl-264, max_tokens 512), the Gemini and
Groq legs are recorded replay from `runs/quorum-chat/proof.json`, and
the dissent and deadline exhibits use injected votes. Each is labelled
in the artifact. Injected votes prove the mechanism, not model
behaviour. The two probe items are constructed and labelled
constructed. The only write in the loop is a counted mock behind an
exact approval string; real GitHub write calls are zero, and the real
write pack is a dry run plan. A landed real write remains an open
deduction, not a claim. The v8 guard was neutral; v13 later confirmed the question intent guard. Nothing in
this loop changes those two facts.

## The loop, stage by stage

1. Repo label semantics profile. The recorded astral-sh/ruff profile
   was learned from 142 disjoint maintainer labelled issues; question
   prior 0.3169. The constructed probe item, a cache setting not
   honored after reload with uncertain intent, lands in the
   symptom_uncertainty cell: n 26, bug rate 0.6923, question rate
   0.2308. Rival gap: a generic classifier applies one taxonomy to
   every repo. Closing this needs the maintainer history, the
   conditional cells and the evidence bar, not a better prompt.
2. Quorum dissent. Portal, Gemini and Groq vote independently.
   Consensus bug by majority, confidence 0.667, Portal dissenting
   question preserved as data. Rival gap: a single model verdict
   hides disagreement; here the losing vote survives and drives the
   next stage.
3. Quorum deadline. With the Groq leg delayed past a 0.25 second
   deadline, the vote is recorded as deadline exceeded, the answered
   votes tie, and the result says tie broken with Portal precedence
   instead of pretending consensus. Rival gap: a slow router stalls
   or silently vanishes in a naive fan out; here it is a recorded
   failure and the tally still completes.
4. Secondary taxonomy proposal. The dissent becomes a held secondary
   question proposal. The ruff profile evidence does not cross the
   preregistered bar, so bug stays primary and question is held, not
   promoted and not discarded. Rival gap: a voting only build has
   nowhere for the losing vote to go.
5. Chat memory and correction. The maintainer asks who dissented,
   corrects the verdict to question, leaves a note, asks what label
   is held, asks for a comparison, and asks the chat to apply the
   label. Chat recalls verdict, dissent, correction and note across
   turns, answers held label question from the correction, and
   refuses to execute the write. Rival gap: a report only build
   makes the maintainer reread; a chat that can write is unsafe.
6. Maintainer correction learning. The chat correction updates the
   profile cell: question rate 0.2308 to 0.2593 after one correction,
   promotion still held. A threshold probe on a copy shows three
   consistent corrections in total cross the bar at question rate
   0.3103 and the same item then promotes to question. Rival gap:
   one correction cannot hijack the taxonomy, consistent corrections
   teach it, and stateless triage relearns nothing.
7. Approval gated write hold. Missing approval blocked, bare APPROVE
   blocked, the exact string APPROVE Godson-droid/repositter-scratch#1
   label question produced exactly one mock write, a second exact
   approval was blocked, real writes zero. The real write pack names
   the single POST, authenticated preflight, sentinel and rollback
   from scripts/real_write_proof.py. Rival gap: autonomy without the
   hold is a liability; the hold without a ready pack is theatre.
8. Benchmark negatives. Preregistered v3 at 0.6889 accuracy, v5 mixed
   negative, v6 infrastructure blocked negative and v8 guard neutral
   and unconfirmed are published beside the wins with the prior
   default standing. Rival gap: a rival showing only wins asks for
   trust; this loop shows its losses with decision records.
9. Multi repo probes. The same constructed uncertainty item promotes
   to question under the recorded ruff profile, other cell n 74,
   question rate 0.3243, and is held under seven other recorded
   profiles including rust-lang/rust with question prior 0.0. The
   recorded multi repo scan fetched 25 plus 25 items. Rival gap: a
   single repo demo cannot show semantics diverging per repo.

Evidence hash chain: every stage is sha256 chained to the previous
stage over canonical content with volatile timing removed.
`repositter.moat.verify_chain` recomputes it offline; editing any
stage claim breaks the chain, which the tests prove by tampering.
Rival gap: screenshots and prose cannot be recomputed.

## Dashboard copy

Section heading: One loop, nine stages, current real write proof scoped (separate from this recorded loop artifact and the historical November scratch label proof).
Lead: RepoSitter does not stop at a verdict. The repo profile shapes
the quorum, the dissent becomes a held proposal, the maintainer
correction teaches the profile, the write stays held until exact
approval, and every stage is hash chained so a judge can recompute
the evidence offline.
Stage cards carry the nine stage names with the numbers above and one
rival gap line each. The honesty strip reads: Recorded Portal vote,
labelled. Injected dissent and deadline exhibits, labelled. Real
one approved real write landed in the current 19 Dec 2026 proof on scratch issue 1, separate from the historical November scratch label proof, event 39928911846. Guard confirmed on v13 fresh holdout. Negatives published.

## Video script segment, about 90 seconds

[0:00] Screen: terminal. Voice: Every triage tool shows a verdict.
RepoSitter shows a loop. One command, nine stages, zero real writes inside this recorded loop artifact; one approved real write landed separately in the current 2026-12-19 proof, distinct from the historical November scratch label proof (docs/REAL_WRITE_LANDED.md).
[0:08] Run scripts/moat_proof.py. Voice: It starts from what this
repo maintainers actually mean by question, learned from 142 labelled
issues, not a generic taxonomy.
[0:20] Quorum stage. Voice: Portal, Gemini and Groq vote
independently. Majority bug, and the Portal dissent for question is
kept, not averaged away. Delay one router and the deadline records
the failure and states the tie.
[0:38] Secondary and correction stages. Voice: The dissent becomes a
held proposal. The profile evidence is not there yet, so it waits.
The maintainer corrects it in chat, the profile rate moves from
0.2308 to 0.2593, and three consistent corrections would flip the
next similar item. One correction teaches, it does not hijack.
[0:58] Gate stage. Voice: The write is held. Wrong approval writes
nothing. The exact approval writes once, mock only, and a second
approval is blocked. Separately, one approved real write landed in the current 19 Dec proof, distinct from the historical November scratch label proof,
19 Dec 2026 on scratch issue 1.
[1:12] Negatives and multi repo stages. Voice: The losses are in the
same artifact: v3, v5, v6 and the unconfirmed v8 guard. The same
item promotes under the ruff profile and is held under seven other
repo profiles.
[1:25] Hash chain line. Voice: Every stage is hash chained. Edit a
claim and the chain breaks. That is the moat: not one mechanism, the
loop between them.

Testnet anchor: closed loop evidence chain head anchored on Nervos CKB testnet, tx 0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, explorer https://testnet.explorer.nervos.org/transaction/0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa, details docs/TESTNET_ANCHOR.md. Testnet only, not mainnet, not Aevum.
