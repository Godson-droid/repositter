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
  const report = reports[selected]
  const done = step >= STEPS.length
  const verdict = useMemo(() => JSON.stringify({
    label: report.suggested_labels[0] ?? report.category,
    category: report.category,
    priority: report.priority,
    summary: report.summary,
  }, null, 2), [report])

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
        lede="These items and verdicts were recorded from the live OpenMinion repository. This page replays the recorded verdict, it does not call Portal from your browser and no API key is exposed. In the pipeline, Portal Gemma is tried first at max_tokens 512 or more, empty reasoning retries at 1024, and 429 or 503 falls back to the bounded subagent."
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
              Run classify route
            </button>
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
