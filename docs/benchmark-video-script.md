# Benchmark video script, Voice 3, about 75 seconds

Scene 1, dashboard interactive demo on screen. Narration: RepoSitter now
proves its triage quality instead of asserting it.

Scene 2, terminal running scripts/benchmark.py, rows landing live.
Narration: Forty five closed issues from four public repositories, labels
stripped before classification, ground truth is the maintainer label.

Scene 3, proof summary. Narration: Accuracy, latency and cost per issue,
with a keyword baseline beside the model so the lift is measured, not
assumed. Fill the three numbers from runs/benchmark/proof.json at record
time, never from memory.

Scene 4, multi repo scan output. Narration: The same scan runs across
three repositories in one pass, newest item and queue shape per repo.

Scene 5, endpoint. Start scripts/classify_server.py, curl POST /classify
with a fresh issue, typed report returns with route and latency.
Narration: One endpoint, Portal Gemma first, fallback behind it, no key
ever echoed.

Scene 6, approval hold replay. Narration: And the write still waits for a
human. Zero writes at hold, exactly one after approval.

Close on dashboard. Narration: RepoSitter, triage a maintainer can audit.
