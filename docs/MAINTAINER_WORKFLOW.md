# Maintainer workflow comparison

What a maintainer actually does with each approach, based on the public
Hackathon 5 field as swept on 16 and 17 December 2026. Rival rows describe
their published proof; anything not published is marked not shown rather
than guessed.

| Step | RepoSitter | Quorum | Camit |
| --- | --- | --- | --- |
| See what is new | Deterministic scan diffs the open queue against agent memory, so already triaged items are not reclassified | Not shown as a queue diff | Not shown as a queue diff |
| Classify | Portal Gemma configured first server side, Gemini hosted hedge fallback; Groq local route only, typed TriageReport, label vocabulary enforced | Gemma votes across three routers, dissent preserved | Conversational triage |
| Trust the verdict | Labelled benchmark with accuracy, latency and cost per issue, keyword baseline beside it | Archived vote timings, no labelled accuracy set shown | No labelled accuracy set shown |
| Approve a write | Dangerous tool held by policy, zero writes at hold, approved resume lands one write in that proof, read back verified | Not shown | Not shown |
| Remember | Memory store census read back, silent refusal caught by read back and retried | Not shown | Not shown |
| Run it yourself | One command verify, offline evidence checks, own key setup, live classify endpoint | Archived proof | Hosted surface |
| SDK currency | openminion 0.1.27 | 0.1.26 in swept proof | 0.1.26 in swept proof |
| Upstream feedback | 22 findings: 1 confirmed merged, 5 filed upstream, 14 self reported, 2 historical | Portal capacity finding | Findings published |

Honest limits: Quorum multi router voting is a real strength RepoSitter
does not copy; a single Gemma route plus fallback is the trade for a held
approval gate and memory. Camit conversational surface is friendlier for a
first look; RepoSitter answers with the interactive recorded demo and the
live endpoint. The benchmark ground truth is maintainer labels, which are
themselves judgement calls, so accuracy is agreement with maintainers, not
objective truth.
