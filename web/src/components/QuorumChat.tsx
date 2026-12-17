import { useState } from 'react'
import { Card, MicroLabel, SectionHeading } from './ui'

const ITEMS = [
  { title: 'Crash on startup with traceback after upgrade', consensus: 'bug', agreement: 'single, Gemini 503 absorbed',
    votes: [['gemini', 'no answer, HTTP 503', '2.573s'], ['groq', 'bug', '3.310s']] },
  { title: 'Docs: how to enable polling', consensus: 'docs', agreement: 'unanimous',
    votes: [['gemini', 'docs', '7.313s'], ['groq', 'docs', '2.207s']] },
  { title: 'Add support for webhook retries', consensus: 'feature', agreement: 'unanimous',
    votes: [['gemini', 'feature', '2.047s'], ['groq', 'feature', '2.527s']] },
  { title: 'Polling is confusing and incompatible with our proxy', consensus: 'docs', agreement: 'unanimous',
    votes: [['gemini', 'docs', '2.180s'], ['groq', 'docs', '4.618s']] },
]

const ANSWERS: [RegExp, string][] = [
  [/compare|all verdicts/, 'Verdict 1 bug, single, Gemini 503 absorbed. Verdict 2 docs unanimous. Verdict 3 feature unanimous. Verdict 4 docs unanimous. No dissent in this recorded run; failures stay in the proof.'],
  [/actually|override|correction/, 'A maintainer correction is recorded in the conversation and held with the proposal at the approval gate. Chat never applies the label or executes a write.'],
  [/remember|note/, 'Notes and corrections live in conversation history and can be recalled later in the chat. Nothing is written to GitHub from chat.'],
  [/benchmark|accuracy/, 'Benchmark: frozen expanded 90 labelled closed issues from four repositories, frozen before the run, v2 ensemble 70.0% accuracy (63 of 90) against a 52.2% keyword baseline; preregistered v3 negative at 68.9%. Feature recall rose 40.0% to 45.0% and remains the published weak spot. V3 boundary adjudication published as a preregistered negative result at 68.9% with feature recall unchanged at 45.0%, so the v2 rubric stays base with v4 taxonomy promotion default. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent (19 of 20), docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands. V6 symptom stated maintainer question, preregistered before any v6 fetch, learned larger disjoint symptom taxonomy profiles from 2000 recent closed issues per repository and ran a fresh holdout of 56 issues in new repositories. Profiles showed symptom stated history is bug dominated, one promotion fired and hurt, and free tier caps across Gemini, Groq and OpenRouter blocked completion at 16 of 56 rows with 40 errors counted wrong, question recall 8.3 percent on that blocked proof. Later completion reached 33 of 56 with 23 errors remaining and question recall 8.3 percent on that proof; V6 remains a negative result and question was not fixed.by v6, docs 61.5 percent and latency improvement from v5 stand, prior default stands. V7 question bundle: question recall 43.3 percent (13 of 30), secondary 73.3 percent (22 of 30), docs 33.3 percent (4 of 12) failed the docs guard; exploratory docs guard amendment accuracy 50.0 percent (27 of 54), docs 66.7 percent (8 of 12), exploratory and fresh confirmation required, prior default stands.'],
  [/approve|apply|label|gate|write/, 'Every GitHub write is held at the approval gate. Chat cannot approve or execute a write; it explains what is held and what approval would do.'],
  [/why|dissent|consensus/, 'Consensus is the majority router vote. Dissent and router failures are preserved per item, never averaged away. Item 1 kept its Gemini 503 in the proof.'],
  [/route|portal|quorum|router/, 'Quorum votes Portal Gemma, Gemini and Groq independently and concurrently. Portal joins when CORTENSOR_API_KEY is set; in this recorded run no Portal key was present, stated plainly. A later Portal Gemma quorum vote was recorded separately on four items: crash, docs and webhook were unanimous with Portal included; polling split, question (Gemini plus Portal) versus feature (Groq), with dissent preserved. Portal latency was 17 to 64 seconds, so Portal quorum runs in deadline mode.'],
  [/finding|upstream/, '22 numbered findings. Upstream issue 805 fix merged as PR 815; issue 1230 replied with redacted evidence.'],
]

export function QuorumChat() {
  const [selected, setSelected] = useState(0)
  const [messages, setMessages] = useState<{ role: string; text: string }[]>([
    { role: 'assistant', text: 'Ask about the benchmark, the approval gate, the routes, or why a verdict won. Recorded proof, no key in your browser.' },
  ])
  const [draft, setDraft] = useState('')
  const item = ITEMS[selected]

  function send() {
    const text = draft.trim()
    if (!text) return
    const hit = ANSWERS.find(([pattern]) => pattern.test(text.toLowerCase()))
    setMessages((m) => [...m,
      { role: 'maintainer', text },
      { role: 'assistant', text: hit ? hit[1] : 'Ask about the benchmark, approval gate, routes, findings, or why a verdict won.' }])
    setDraft('')
  }

  return (
    <section id="quorum" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
      <SectionHeading
        eyebrow="Multi router quorum and maintainer chat"
        title="Routers vote, dissent stays, maintainers can ask"
        lede="Recorded live run: Gemini and Groq voted concurrently on four items, three unanimous, one Gemini 503 absorbed with the failure kept in proof. A later Portal Gemma quorum vote was recorded separately on four items: crash, docs and webhook were unanimous with Portal included; polling split, question (Gemini plus Portal) versus feature (Groq), with dissent preserved. Portal latency was 17 to 64 seconds, so Portal quorum runs in deadline mode. Portal Gemma joins the quorum when CORTENSOR_API_KEY is set; no Portal key was present in this run and none is exposed here. The chat below replays grounded answers; the live endpoint is POST /chat and POST /quorum."
      />
      <div className="mt-10 grid gap-8 lg:grid-cols-2">
        <Card className="p-6 sm:p-8">
          <MicroLabel>Recorded quorum items</MicroLabel>
          <div className="mt-4 space-y-3">
            {ITEMS.map((r, i) => (
              <button key={r.title} onClick={() => setSelected(i)}
                className={`w-full rounded-panel border p-4 text-left transition ${i === selected ? 'border-teal-300 bg-night-800' : 'border-line bg-night-900 hover:bg-night-800'}`}>
                <span className="block text-dense font-medium text-moon-100">{r.title}</span>
                <span className="mt-1 block font-mono text-[12px] text-moon-400">consensus {r.consensus} · {r.agreement}</span>
              </button>
            ))}
          </div>
          <div className="mt-6 space-y-3">
            {item.votes.map(([router, vote, seconds]) => (
              <div key={router} className="flex items-center justify-between rounded-panel border border-line bg-night-900 p-4">
                <span className="font-mono text-[13px] text-moon-100">{router}</span>
                <span className="text-dense text-moon-300">{vote}</span>
                <span className="font-mono text-[12px] text-teal-300">{seconds}</span>
              </div>
            ))}
          </div>
        </Card>
        <Card className="p-6 sm:p-8">
          <MicroLabel>Maintainer chat demo</MicroLabel>
          <div className="mt-4 max-h-80 space-y-3 overflow-y-auto">
            {messages.map((m, i) => (
              <div key={i} className={`rounded-panel border p-4 ${m.role === 'maintainer' ? 'border-teal-300 bg-night-800' : 'border-line bg-night-900'}`}>
                <span className="font-mono text-[11px] uppercase text-moon-400">{m.role}</span>
                <p className="mt-1 text-dense text-moon-100">{m.text}</p>
              </div>
            ))}
          </div>
          <div className="mt-4 flex gap-3">
            <input value={draft} onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') send() }}
              placeholder="Compare verdicts? Why did docs win? Benchmark?"
              className="w-full rounded-full border border-line bg-night-900 px-5 py-3 text-dense text-moon-100" />
            <button onClick={send} className="rounded-full bg-teal-300 px-6 py-3 font-semibold text-night-950">Ask</button>
          </div>
        </Card>
      </div>
    </section>
  )
}
