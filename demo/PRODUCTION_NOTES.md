# RepoSitter demo video: production notes

Produced 2026-11-19 following DEMO.md. Nothing was uploaded or submitted anywhere.

## Deliverables

- repositter-demo.mp4: 2 minutes 58 seconds (178.1 s), 1920x1080, H.264 video with AAC narration, burned in captions.
- repositter-demo.srt: sidecar captions, same text and timings as the burned in captions (28 cues).
- Narration voice: UK male, avocado_v2:magnus, first person as the builder.

## Segment sources: live versus committed artifacts

| Segment | Content | Source |
| --- | --- | --- |
| 0 | Problem intro over the openminion issues page | Live screenshot captured 2026-11-19 (the page now shows 80 open issues; the runbook wording about 25 open items refers to the fetched page size, so the narration does not quote a count) |
| 1 | Project shape: ls, config head, skill list, doctor | Live terminal captures, 2026-11-19. The doctor output is shown as its first 8 stdout lines via head, exactly as captured |
| 2 | Full run on openminion/openminion, reports, held write | Committed artifacts from run-01-openminion (2026-11-16), after the live attempt failed (see deviations). Narration says "from the project records" so the framing is explicit on screen |
| 3 | Memory skip via the scan probe | Committed artifact runs/probe-scan/scan.json (already triaged: 759), after the live probe failed (see deviations) |
| 4 | Gate executed on the scratch repo, label visual | Committed artifacts from run-09-scratch (report, held prompt, resumed confirmation), plus a live screenshot of the scratch issues page captured 2026-11-19 showing the documentation label on issue 3. Narration frames it as "the proof run" |
| 5 | Relay request count close | Live capture, 2026-11-19: grep count 501 at capture time |

## What the live attempts did today (all real, all logged under runs/)

- demo-01 (segment 2 attempt): the scan stage failed with a Groq provider error (tool call arguments failed to parse as JSON), the classify stage still produced reports for PR 801 and PR 802 from the fallback items, and the record stage then looped on HTTP 413 responses (session context too large) until the run was stopped manually. 55 relay requests used. Per the runbook fallback rule the segment uses run-01-openminion artifacts instead.
- scan probe (segment 3 attempt, run twice including one restart casualty): the scan stage failed both times with HTTP 413 from Groq (request too large for the model on the free tier tokens per minute limit). The committed probe artifact was not overwritten and is what the video shows.
- demo-scratch (segment 4 attempt): scan, classify and record all succeeded live (a fresh report for scratch issue 3: docs, low, documentation; 33 relay requests). The propose stage then returned success with zero tool calls and never engaged the policy gate, the zero tool call behaviour documented as F16 and F20 in FINDINGS.md, so no write executed. The GitHub timeline for issue 3 confirms the only labelling event is the run-09 one (2026-11-18T00:29:17Z). The segment therefore presents the run-09 proof run, as the runbook and the task brief prescribe.
- Total relay requests today: 397 at the start of production, 501 at the final capture (104 used).

## Narration script as recorded

1. (Segment 0) Maintainers drown in untriaged issues. RepoSitter is a triage agent on the OpenMinion SDK. It reads a repo's open issues and pull requests, skips the ones it already triaged in earlier runs, classifies the new ones, and never writes to GitHub without a human saying yes.
2. (Segment 1) Everything starts from config. The target repo and the single pinned free model are values in this file, not hard coded. And the triage rubric is an OpenMinion skill. It had to be ingested and admitted before the agent could load it. That story is in FINDINGS.
3. (Segment 2) Here is a full run against the OpenMinion repo, from the project records. It scans first: loads the rubric skill, fetches the open items, and checks memory, so items it has already triaged get skipped. A delegated subagent then classifies each new item against the rubric, and the results are recorded in persistent memory. Every item gets a typed report: category, priority, a summary, suggested labels, and a next action. The agent wanted to apply this label. The policy engine paused the run. Nothing was written to GitHub.
4. (Segment 3) Here is the scan stage on its own, in a fresh session. It fetches the open items and checks them against persistent memory. Same repo, new session. The only reason it skips these is persistent memory. That is the whole point of a sitter: it remembers what it already looked at.
5. (Segment 4) And here is the same gate on my scratch repo, from the proof run. The report lands first. Then the agent proposes the documentation label, and the policy engine holds it again, waiting for a human. This time I approve. I answer yes on the same thread, the run resumes, and the write executes. And there it is on GitHub: the documentation label on issue 3, applied only after approval.
6. (Segment 5) Every model request is counted in the relay log, because on a free tier the budget is real: one run costs far more requests than its visible tool calls, thanks to runtime internal helper calls. All of that, plus twenty findings with reproductions, is in FINDINGS.

## Deviations from DEMO.md

- Segments 2, 3 and 4 use committed artifacts under the runbook's own fallback rule, for the live failure reasons documented above. Segment 2 and 4 narration wording was adjusted so the video itself states that the footage comes from project records and the proof run, rather than implying a live run.
- The closing line says twenty findings, not fourteen: FINDINGS.md now runs F1 to F20 (F20 was added after the runbook was written).
- Segment 1 shows the doctor output trimmed to its first 8 stdout lines (the full block is long); the trim is a plain head of the real capture, nothing was edited inside the lines shown.
- Segment 2 runs 52 seconds against a 48 second target in the runbook shot list; total runtime still lands at 2:58, inside the 2:30 to 3:40 window.
- The runbook's segment 3 framing ties the probe to the segment 2 run ("triaged minutes ago"). Because segment 2 shows run-01 and the probe artifact predates it, the narration instead makes the general memory point, which is what the artifact on screen actually proves (issue 759 skipped from memory in a fresh session).
- Browser screenshots were taken with a local Playwright Chromium through a loopback relay to the sandbox egress proxy, because the managed browser binary refuses command line use and direct proxy tunnelling from the headless shell fails. The screenshots are genuine full page captures of the live GitHub pages.
- Two production runs were lost to environment restarts mid capture (one probe attempt, one screenshot helper); both were rerun. No footage in the final video comes from the interrupted attempts.

## Verification

- ffprobe: duration 178.13 s, video 1920x1080 H.264, audio AAC.
- Frames spot checked at 6, 30, 62, 88, 106, 128, 150 and 168 seconds: correct visuals per segment, captions legible and synchronised with the narration.
- Audio levels: narration peaks at -5.4 dB, present throughout its segments.
- No source files were modified. New files from production live under demo/ and runs/demo-01, runs/demo-scratch (run artifacts only).
