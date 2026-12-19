# Market, pricing and the maintainer pilot

Stated plainly first: RepoSitter has two external user runs recorded, by Pax and Samuel,
on 19 Dec 2026. Pax, an outside user, ran the hosted demo with no
sign in and no GitHub writes: five openminion issues classified in
5.7 to 6.3 seconds each (requests b8d26adfad404be1 question on 1304,
264d4ec16d7d48f4 bug on 1303, 614ab02382074ece bug on 1301,
431955c0375443bd bug on 1299, 8a9b54d52c9c4cde bug on 1289 against
the maintainer enhancement label), quorum bug in 16.062 seconds
(request 6eceeb297f1645a6), and closed loop docs on 1304 in 5.691
seconds (request aa22eceed6de4db5, differing from the standalone
question verdict). All seven calls were Gemini carried after the
5 second hedge, Portal not achieved in those calls; a hosted Portal
completion landed separately the same day. Full record:
docs/EXTERNAL_USER_RUN_2026_12_19.md. Samuel, the second external user, made seven live submissions on 19 Dec 2026, all Gemini carried: five classify submissions (issues 1295, 1294, 1293, 1292 and 1290) all returned bug in about six seconds each; issue 1290 rerun with wait for Portal completion returned bug in 80.782 seconds, Portal completion not achieved; and closed loop issue 1295 returned consensus bug in 15.918 seconds, Gemini vote counted and Portal vote not counted. Earlier landed Portal completion records remain separate dated records and are not his result. Full record: docs/EXTERNAL_USER_RUN_2_2026_12_19.md. Those are two external user runs,
not a maintainer pilot scorecard, not traction, not willingness to
pay and not revenue. Alex Chernysh is not counted as a user. What
follows is the buyer problem, the measured unit cost, a proposed
price, and a concrete route for an external maintainer to try it.
Pricing is a proposal to test, not a price anyone has paid.

## The buyer and the pain

The buyer is a maintainer of an active open source repository whose
issue queue grows faster than triage time. The pain is specific:

- Every new issue needs a first read: bug, feature, docs or question,
  how urgent, which labels, what happens next. That read is repeated
  from scratch each session because nothing remembers it.
- Automated labelling that writes without asking is a trust problem.
  A wrong label or comment in public costs more than no label.
- Triage quality is usually unmeasured. A maintainer cannot tell
  whether a bot agrees with their own labelling or is guessing.

RepoSitter answers those three in order: it diffs the open queue
against persistent memory so already triaged items are not
reclassified, it holds every GitHub write behind a human approval
gate with zero writes at hold and read back verification after an
approved write, and it publishes a labelled benchmark with accuracy,
latency and cost beside a keyword baseline, negatives included
(docs/BENCHMARK.md).

## Measured unit cost

Modelled cost is $0.2588 per 1000 issues, from the v2 capability
remedy ensemble run in docs/BENCHMARK.md: 74,399 input tokens and
20,218 output tokens over the frozen expanded 90, priced at the
caller supplied rates stated there, $0.15 per million input tokens
and $0.60 per million output tokens. The run used a free tier, so
this is a modelled paid equivalent, not an invoice. At that rate the
model cost of triaging 1000 issues is about twenty six cents, which
means model cost is not the constraint on pricing; hosting,
reliability and maintainer trust are.

Latency context from the same run: mean 5.500s, p50 3.798s,
p95 23.327s per issue including ensemble adjudication and free tier
retry waits, reported as measured. The hosted classify path hedges
a fallback in after 5s; the 2026-12-18 live smoke returned HTTP 200
in 9.965s (docs/HOSTED_JUDGE_PATH.md, docs/VISUALS.md).

## Proposed pricing (untested)

| Tier | Price | What it is |
| --- | --- | --- |
| Self hosted | Free | Clone the repo, run it with your own provider key, your own GitHub token. No account, no telemetry claim, approval gate unchanged. This tier exists today. |
| Hosted, per repository | Proposed $9 per repository per month | Hosted classify and quorum endpoints, scheduled scans of one repository, memory kept between runs, approval gate and read back verification included. Not built as a billing product; the hosted judge path proves the endpoints, not a checkout. |
| Hosted, team | Proposed $29 per month for up to five repositories | Same as hosted per repository across a small org, shared label vocabulary. Also a proposal only. |

Why per repository and not per issue: at $0.2588 modelled model cost
per 1000 issues, per issue pricing would be metering noise. A flat
per repository price matches how maintainers budget and removes any
incentive to classify less. The proposed prices are set against the
maintainer time saved on first reads, not against model cost, and
they remain hypotheses until a maintainer pays one. Nobody has.

## What is proven and what is not

Proven, with artifacts in this repo: 653 collected tests passing,
offline evidence verifier 28/28, live probes 108/108 across
9 clusters, the approval gate holding with zero writes and landing
one verified write in the current 19 Dec 2026 proof on approval, separate from the historical November scratch label proof, cross run memory skipping
already triaged items, Portal Gemma configured first server side with Gemini carrying earlier dated hosted classify and quorum attempts and a genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false, and a labelled benchmark whose weak fresh holdouts are
published beside the frozen set result.

Not proven: any external maintainer pilot scorecard, any willingness to
pay, accuracy on a repository whose taxonomy was not in the
benchmark, and behaviour under a queue far larger than the
25 item scans recorded so far. The findings record is also stated
at its real strength: 22 numbered findings, 1 maintainer confirmed
with merged fix, 5 filed upstream without maintainer confirmation,
14 self reported, 2 historical
(docs/FINDINGS_CONFIRMATION_MATRIX.md).

## External maintainer pilot: 15 minute trial

This is the route offered to a maintainer who wants to test
RepoSitter on their own repository. It needs no payment, no account
with the author, and no GitHub write.

1. Clone and verify (about 5 minutes). Python 3.11 or newer.

   ```bash
   git clone https://github.com/Godson-droid/repositter
   cd repositter
   python3 -m venv .venv
   .venv/bin/pip install -r requirements-dev.txt
   .venv/bin/python scripts/verify_all.py
   ```

   That runs the offline evidence verifier and the test suite, so
   the claims above can be checked before trusting anything.

2. Point it at your repository, read only (about 5 minutes). With
   your own free Groq key:

   ```bash
   export GROQ_API_KEY=<your key>
   .venv/bin/python scripts/judge_setup.py --provider groq
   .venv/bin/python run.py --target <owner>/<repo> --run-name pilot-01 --max-items 5 --no-propose
   ```

   `--no-propose` keeps the run read only on GitHub. Public
   repositories need no GitHub credential for reads. Reports land
   in `runs/pilot-01/` as JSON plus a readable `reports.md`.

3. Judge the output against your own labels (about 5 minutes). For
   each of the five reports, mark category, priority and suggested
   labels right or wrong by your taxonomy. That agreement rate on
   your queue is the only accuracy number that matters to you, and
   it is exactly the number the benchmark cannot give you.

What the maintainer gets: five typed triage reports on their own
live queue, a memory record so a second run skips those items, and
the full artifact trail to inspect. What stays in their control:
nothing is written to GitHub in the trial, and even with the propose
stage enabled, a write pauses for explicit approval and is verified
by read back afterwards.

The feedback ask, in exchange: the five right or wrong marks, any
label your taxonomy uses that the rubric vocabulary missed, and
whether the approval gate is the right trust model or friction you
would remove. Negative answers are as useful as positive ones and
will be recorded as pilot feedback, not edited into a testimonial.
Until a maintainer completes this scorecard, the maintainer pilot
count stays zero. The two external user runs by Pax and Samuel on 19 Dec 2026
stands separately in docs/EXTERNAL_USER_RUN_2026_12_19.md and is not
converted into pilot agreement or willingness to pay.

Visuals: docs/VISUALS.md. Judge path: JUDGE.md.
