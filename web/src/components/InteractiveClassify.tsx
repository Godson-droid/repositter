import { useEffect, useMemo, useState } from 'react'
import { data } from '../lib/data'
import { Card, Chip, MicroLabel, SectionHeading } from './ui'

const STEPS = [
  'Load recorded live item',
  'Check persistent memory',
  'Portal Gemma route, max_tokens 512 floor',
  'Validate typed TriageReport',
  'Hold write at approval gate',
]

export function InteractiveClassify() {
  const reports = data.reports
  const [selected, setSelected] = useState(0)
  const [step, setStep] = useState(-1)
  const [endpoint, setEndpoint] = useState('http://127.0.0.1:8765')
  const [live, setLive] = useState<string>('')
  const [liveBusy, setLiveBusy] = useState(false)
  const report = reports[selected]
  const done = step >= STEPS.length
  const verdict = useMemo(() => JSON.stringify({
    label: report.suggested_labels[0] ?? report.category,
    category: report.category,
    priority: report.priority,
    summary: report.summary,
  }, null, 2), [report])

  async function runLive() {
    setLiveBusy(true); setLive('')
    try {
      const res = await fetch(`${endpoint.replace(/\/$/, '')}/classify`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repo: 'openminion/openminion', number: report.item_number, kind: report.item_kind, title: report.title, body: report.summary }),
      })
      const payload = await res.json()
      setLive(JSON.stringify(payload, null, 2))
    } catch (err) {
      setLive(`Live endpoint unreachable from this browser (${String(err)}). Start it locally with: python3 scripts/classify_server.py --port 8765, with CORTENSOR_API_KEY set for Portal Gemma or a Groq key for the fallback route. The replay above remains the recorded proof.`)
    } finally { setLiveBusy(false) }
  }

  useEffect(() => {
    if (step < 0 || done) return
    const id = window.setTimeout(() => setStep(step + 1), 650)
    return () => window.clearTimeout(id)
  }, [step, done])

  return (
    <section id="interactive" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
      <SectionHeading
        eyebrow="Interactive classify demo"
        title="Pick a recorded live item and run the route"
        lede="These items and verdicts were recorded from the live OpenMinion repository. Replay the recorded verdict, or use Classify live against your locally run endpoint with your own key in that local process. This hosted page exposes no API key. In the pipeline, Portal Gemma is tried first at max_tokens 512 or more, empty reasoning retries at 1024, and 429 or 503 falls back to the bounded subagent."
      />
      <Card className="mt-10 p-6 sm:p-8">
        <div className="grid gap-8 lg:grid-cols-2">
          <div>
            <MicroLabel>Recorded live items</MicroLabel>
            <div className="mt-4 space-y-3">
              {reports.map((r, i) => (
                <button key={r.item_number} onClick={() => { setSelected(i); setStep(-1) }}
                  className={`w-full rounded-panel border p-4 text-left transition ${i === selected ? 'border-teal-300 bg-night-800' : 'border-line bg-night-900 hover:bg-night-800'}`}>
                  <span className="font-mono text-[12px] text-moon-400">#{r.item_number} · {r.item_kind}</span>
                  <span className="mt-1 block text-dense font-medium text-moon-100">{r.title}</span>
                </button>
              ))}
            </div>
            <button onClick={() => setStep(0)} className="mt-6 rounded-full bg-teal-300 px-6 py-3 font-semibold text-night-950">
              Run classify route replay
            </button>
            <div className="mt-8">
              <MicroLabel>Or run it live against your own endpoint</MicroLabel>
              <p className="mt-2 text-small text-moon-500">No key lives in this page. Run <span className="font-mono">python3 scripts/classify_server.py --port 8765</span> locally with your own Portal or Groq key in the environment, then classify the selected item for real. Browsers may block a public page calling localhost; if so the error says so and the replay stands.</p>
              <div className="mt-3 flex flex-wrap gap-3">
                <input value={endpoint} onChange={(e) => setEndpoint(e.target.value)} aria-label="Classify endpoint base URL"
                  className="min-w-56 flex-1 rounded-full border border-line bg-night-900 px-4 py-2 font-mono text-[12.5px] text-moon-100" />
                <button onClick={runLive} disabled={liveBusy} className="rounded-full border border-teal-300 px-5 py-2 font-semibold text-teal-200 disabled:opacity-50">
                  {liveBusy ? 'Classifying live...' : 'Classify live'}
                </button>
              </div>
              {live ? <pre className="mt-4 max-h-80 overflow-auto rounded-panel bg-night-950 p-5 font-mono text-[12px] leading-relaxed text-teal-200">{live}</pre> : null}
            </div>
          </div>
          <div>
            <MicroLabel>Route replay</MicroLabel>
            <ol className="mt-4 space-y-3">
              {STEPS.map((s, i) => (
                <li key={s} className={`rounded-panel border p-4 ${step > i ? 'border-teal-300 text-moon-100' : 'border-line text-moon-500'}`}>
                  {step > i ? '✓ ' : step === i ? '● ' : '○ '}{s}
                </li>
              ))}
            </ol>
            {done ? (
              <div className="mt-6">
                <div className="flex gap-2"><Chip tone="iris">{report.category}</Chip><Chip tone="amber">{report.priority} priority</Chip></div>
                <pre className="mt-4 overflow-auto rounded-panel bg-night-950 p-5 font-mono text-[12.5px] leading-relaxed text-teal-200">{verdict}</pre>
                <p className="mt-4 text-dense text-moon-300">{report.suggested_next_action}</p>
                <p className="mt-3 text-small text-moon-500">Recorded verdict replay. Portal proof: Gemma usable JSON at 512 tokens, bug confidence 0.95 on a real pipeline item. No GitHub write happens without approval.</p>
              </div>
            ) : null}
          </div>
        </div>
      </Card>
    </section>
  )
}
