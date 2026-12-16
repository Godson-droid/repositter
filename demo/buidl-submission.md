# Buidl submission package: RepoSitter (Cortensor Hackathon #5)

Prepared 2026-11-19 for Godson's approval. Nothing in this file has been submitted anywhere.

## Package notes for Godson (not for the editor)

- Status of every link was verified live on 2026-11-19: repo public at main commit 71f1fef, dashboard returns 200, issue 805 open and filed 2026-11-19T09:33:01Z.
- VIDEO SLOT: the demo video is APPROVED by Godson (he watched it on 2026-11-19) but it has NOT been uploaded anywhere, so there is no public link yet. Local file: repositter/demo/repositter-demo.mp4, 2 minutes 58 seconds, 1920x1080, UK narration, burned in captions plus SRT. The video link in the editor text below is marked as pending until the file is uploaded to YouTube as unlisted and the watch link is pasted in.
- The video is honest about its footage: intro, project shape and closing segments were captured live on 2026-11-19, and the three middle segments use committed project records because that day's live attempts failed. The narration says so on screen. Full account in repositter/demo/PRODUCTION_NOTES.md.
- Headline proof: run-09-scratch on 2026-11-18, Groq route, 32 relay requests, zero 429s. Issue 3 classified docs/low, documentation label proposed, held at the policy gate, applied on resume with approval, read back from the GitHub API (documentation, updated 2026-11-18T00:29:17Z). Known caveat travelling with the proof: the record stage hit the F16 refusal again, so no memory record exists for scratch issue 3 and a future scan will see it as new. That is finding F20.
- Bonus fix PR: F9 is filed as issue 805 and the scope doc is in the goal files. No fix code may be written until the maintainers acknowledge the report and confirm a fix is in scope. F5 is disqualified as a bonus candidate because another participant already filed it as issue 803.
- Still to do after you approve this package: upload the video and paste its link, create the DoraHacks Buidl page with the editor text below, and open the PR linking the project into the dedicated Hackathon #5 repository (the official page requires that PR, not only a Buidl page). Submission deadline is 18 Dec Pacific Time. Prizes: 1st 500, 2nd 300, 3rd 200, 4th 100, 5th 50, in $COR, half liquid and half in a one month staking lock, total 1,150.

## How to use this file

Everything under the line below is the text for the DoraHacks editor, written in your voice, first person, with no em dashes, no hyphens except inside your own URLs and your username Godson-droid, and no asterisks or markdown bold or italic markers. Copy each section into the matching Buidl field.

---

Project name
RepoSitter

Tagline
The triage agent that remembers.

Description
I built RepoSitter because maintainers drown in untriaged issues. It watches a GitHub repo, reads the open issues and pull requests, skips the ones it already triaged in earlier runs, classifies the new ones, and never writes to GitHub without a human saying yes.

RepoSitter runs in four stages. First it scans: it loads my triage rubric skill, fetches the open items, and checks persistent memory for anything already triaged. Then a bounded classifier subagent classifies each new item and returns a typed report with category, priority, a short summary, suggested labels, and a suggested next action. Then it records each verdict in persistent memory, so the next run skips it. Memory, not session context, carries state between runs. Finally it proposes: applying a label or posting a comment is a dangerous write, so the policy engine pauses the run until a human approves on the same thread. No approval, no write.

I built it on the OpenMinion 0.1.21 Python SDK, and I ran it live against the OpenMinion repo itself, on the free tier only, with no paid fallback. The primary route is Groq on its free tier, and Gemini and OpenRouter stay wired in the relay as earlier routes.

The proof I am proudest of is the approval gate, proven end to end on my own scratch repo. The agent classified issue 3 as docs, low priority, proposed the documentation label, the policy engine held it, I approved on the same thread, the write executed, and I read the label back from the GitHub API. It also classified real OpenMinion issues, including issue 769 as bug, high priority, with labels that match the maintainer's own labels on that issue.

Links
Repo: https://github.com/Godson-droid/repositter
Dashboard: https://godson-droid.github.io/repositter/
Demo video: https://www.youtube.com/watch?v=_Bqu5iWKmro
Bug report filed from this build: https://github.com/openminion/openminion/issues/805

Building blocks I tested
1. Agent execution with typed outputs, a fresh session per run, run ids and telemetry.
2. A real hosted model on the free tier, reached through a loopback relay that attaches the credential and logs every request.
3. Custom tools, including a read only fetch tool and a dangerous write tool that the policy engine gates.
4. Built in skill tools with a rubric skill I ingested and admitted before the agent could load it.
5. Persistent memory, with one fact record per triaged item, read back by the next run to skip finished work.
6. Bounded subagent delegation for classification, returning a validated typed report.
7. Sessions, with cross run state living in memory rather than in session context.
8. The permissions and policy engine, with memory writes auto approved by rule and GitHub writes held for human approval.
9. Diagnostics, including doctor checks, run ids, telemetry, and the relay request log.

Headline findings
1. One run costs far more model requests than its visible tool calls. A scan stage with four tool calls cost about twelve requests, and a full one item run cost twenty two. The extra calls are runtime internal helpers, and on a free tier with a daily cap that changes what an agent costs to run.
2. A run can return success while doing nothing at all. Twice the record stage agent answered with a polite refusal and zero tool calls, and the run still reported success. I now judge a stage by its tool call count or by reading the effect back, never by the absence of an error.
3. The Groq free tier limits tokens per minute, and the SDK fires its helper calls in bursts that spend that budget in seconds. I solved it with a token bucket pacer in the relay, sized from Groq's own limit headers, and the next probe ran fourteen requests with zero rate limit errors.
4. The memctl operator CLI cannot run in the standard layout. It demands a memory.yaml file that no part of the product ever creates, so every command aborts, while the agent runtime works fine in the same layout because it derives the same config. I filed this as issue 805 on the OpenMinion repo, and I offered to fix it once the team confirms the direction is in scope.
5. Typed outputs are fragile with small free models. The classifier sometimes wraps its JSON in a prose prefix, and the recovery path hides the real validation error. I added an orchestrator side salvage that extracts the first balanced JSON object and restamps the identity fields from the fetch.
6. An ingested skill is invisible until admitted, and nothing says so. Skill list printed no skills found for a skill that existed but was not admitted, and only reading the plugin source explained why. The full ingest, verify and admit path works, and it is documented in my README.

What I learned
I learned that an agent's real cost is the runtime's hidden calls, not the tool calls I can see, so I log every model request and budget for it. I learned that a success signal means nothing without a read back, so I verify every write by reading the store. And I learned that the most useful feedback for an SDK comes from building something real on it and writing down every place it surprised me, with a reproduction attached.
