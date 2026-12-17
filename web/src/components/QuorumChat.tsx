import { useState } from 'react'
import { Card, MicroLabel, SectionHeading } from './ui'

const ITEMS = [
  { title: 'Crash on startup with traceback after upgrade', consensus: 'bug', agreement: 'unanimous', votes: [['portal', 'bug 0.98', '47.341s'], ['gemini', 'bug', 'recorded'], ['groq', 'bug', '3.310s']] },
  { title: 'Docs: how to enable polling', consensus: 'docs', agreement: 'unanimous', votes: [['portal', 'docs 0.98', '64.292s'], ['gemini', 'docs', '7.3s'], ['groq', 'docs', '2.207s']] },
  { title: 'Add support for webhook retries', consensus: 'feature', agreement: 'unanimous', votes: [['portal', 'feature 0.98', '37.674s'], ['gemini', 'feature', '2.047s'], ['groq', 'feature', '2.527s']] },
  { title: 'Polling is confusing and incompatible with our proxy', consensus: 'question', agreement: 'majority question, Groq dissent (feature)', votes: [['portal', 'question 0.90', '17.050s'], ['gemini', 'question', 'recorded'], ['groq', 'feature', 'recorded']] },
]

const ANSWERS: [RegExp, string][] = [
  [/compare|all verdicts/, 'Verdict 1 bug unanimous (Portal 0.98). Verdict 2 docs unanimous (Portal 0.98). Verdict 3 feature unanimous (Portal 0.98). Verdict 4 question majority: Gemini and Portal question (Portal 0.90), Groq feature dissent preserved.'],
  [/actually|override|correction/, 'A maintainer correction is recorded in the conversation and held with the proposal at the approval gate. Chat never applies the label or executes a write.'],
  [/remember|note/, 'Notes and corrections live in conversation history and can be recalled later in the chat. Nothing is written to GitHub from chat.'],
  [/benchmark|accuracy/, 'Benchmark: 90 labelled closed issues frozen before the run, v2 preregistered ensemble 70.0% accuracy (63 of 90) against a 52.2% keyword baseline, up from v1 68.9% (62/90). Feature recall rose 40.0% to 45.0% and remains the published weak spot.'],
  [/approve|apply|label|gate|write/, 'Every GitHub write is held at the approval gate. Chat cannot approve or execute a write; it explains what is held and what approval would do.'],
  [/why|dissent|disagree|portal/, 'Portal Gemma voted live: crash bug 0.98, docs docs 0.98, webhook retries feature 0.98, polling question 0.90. On polling, Gemini joined Portal on question while Groq dissented with feature; the split is recorded and held for a human instead of being overwritten.'],
  [/route|portal|gemma/, 'Portal Gemma voted live on all four quorum items (bug 0.98, docs 0.98, feature 0.98, question 0.90); the panel above shows every Portal, Gemini and Groq vote.'],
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
        lede="Recorded live run: Portal (Gemma), Gemini and Groq voted on four items: crash, docs and webhook unanimous; polling split question (Gemini + Portal) vs feature (Groq) absorbed with the failure kept in proof. Portal Gemma joins the quorum when CORTENSOR_API_KEY is set; no Portal key was present in this run and none is exposed here. The chat below replays grounded answers; the live endpoint is POST /chat and POST /quorum."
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
