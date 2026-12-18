import { useEffect, useMemo, useState } from 'react'
import { data } from '../lib/data'
import {
  checkHealth,
  configuredLiveEndpoint,
  defaultLiveEndpoint,
  liveModeLabel,
  postLive,
  resolveLiveEndpoint,
  type HealthStatus,
} from '../lib/liveEndpoint'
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
  const [resolved] = useState(resolveLiveEndpoint)
  const [endpoint, setEndpoint] = useState(resolved.autoLive ? resolved.endpoint : defaultLiveEndpoint)
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [customTitle, setCustomTitle] = useState('')
  const [customBody, setCustomBody] = useState('')
  const [live, setLive] = useState<string>('')
  const [liveMode, setLiveMode] = useState<string>('')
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
    setLiveBusy(true); setLive(''); setLiveMode('')
    try {
      const { payload } = await postLive(endpoint, '/classify', {
        repo: 'openminion/openminion',
        number: customTitle.trim() ? 0 : report.item_number,
        kind: report.item_kind,
        title: customTitle.trim() || report.title,
        body: customBody.trim() || report.summary,
      }, 100000)
      setLiveMode(liveModeLabel(payload))
      setLive(JSON.stringify(payload, null, 2))
    } catch (err) {
      setLive(configuredLiveEndpoint
        ? `Hosted live endpoint unreachable from this browser (${String(err)}). The replay above remains the recorded proof.`
        : `Live endpoint unreachable from this browser (${String(err)}). Start it locally with: python3 scripts/classify_server.py --port 8765, with CORTENSOR_API_KEY set for Portal Gemma or a Groq key for the fallback route. The replay above remains the recorded proof.`)
    } finally { setLiveBusy(false) }
  }

  useEffect(() => {
    if (!resolved.autoLive) {
      setHealth({ state: 'unreachable', detail: 'no hosted service attached to this page yet; add ?api=<service base URL> or run the endpoint locally. Recorded replay below.' })
      return
    }
    let cancelled = false
    void checkHealth(resolved.endpoint, (status) => {
      if (!cancelled) setHealth(status)
    })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (step < 0 || done) return
    const id = window.setTimeout(() => setStep(step + 1), 650)
    return () => window.clearTimeout(id)
  }, [step, done])

  return (
    <section id="interactive" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
      <SectionHeading
        eyebrow="Live classify, replay as fallback"
        title="Classify a real item live, or paste your own"
        lede="Live first: the hosted service classifies through Portal Gemma when its server key is set, then Gemini, Groq and OpenRouter fallbacks, with every attempt recorded. No key lives in this page. Pick a recorded item or paste your own title and body. Recorded replay stays available if the service is unreachable, and demo mode is labelled when no provider key is configured on the service."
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
            {health ? (
              <p className="mt-5 rounded-panel border border-line bg-night-900 p-4 text-small text-moon-300" role="status">
                <span className={health.state === 'live' ? 'text-teal-300' : 'text-amber-300'}>
                  {health.state === 'live' ? '● Live service' : health.state === 'demo' ? '● Demo mode service' : health.state === 'unreachable' ? '○ Replay only' : '● Checking service'}
                </span>{' '}{health.detail}
              </p>
            ) : null}
            <div className="mt-6 space-y-3">
              <MicroLabel>Or paste your own issue</MicroLabel>
              <input value={customTitle} onChange={(e) => setCustomTitle(e.target.value)}
                placeholder="Issue title, for example: Crash on startup after upgrade"
                aria-label="Custom issue title"
                className="w-full rounded-panel border border-line bg-night-900 px-4 py-3 text-dense text-moon-100" />
              <textarea value={customBody} onChange={(e) => setCustomBody(e.target.value)}
                placeholder="Issue body (optional)"
                aria-label="Custom issue body" rows={3}
                className="w-full rounded-panel border border-line bg-night-900 px-4 py-3 text-dense text-moon-100" />
            </div>
            <div className="mt-6 flex flex-wrap gap-3">
              <button onClick={runLive} disabled={liveBusy} className="rounded-full bg-teal-300 px-6 py-3 font-semibold text-night-950 disabled:opacity-50">
                {liveBusy ? 'Classifying live...' : 'Classify live'}
              </button>
              <button onClick={() => setStep(0)} className="rounded-full border border-line px-6 py-3 font-semibold text-moon-100">
                Run classify route replay
              </button>
            </div>
            <div className="mt-8">
              <MicroLabel>Live endpoint</MicroLabel>
              <p className="mt-2 text-small text-moon-500">{configuredLiveEndpoint
                ? 'No key lives in this page. The hosted service holds the provider keys in its environment and answers live, or in clearly labelled demo mode when no key is configured there. The replay above remains the recorded proof.'
                : <>No key lives in this page. Run <span className="font-mono">python3 scripts/classify_server.py --port 8765</span> locally with your own Portal or Groq key in the environment, then classify the selected item for real. Browsers may block a public page calling localhost; if so the error says so and the replay stands.</>}</p>
              <div className="mt-3 flex flex-wrap gap-3">
                <input value={endpoint} onChange={(e) => setEndpoint(e.target.value)} aria-label="Classify endpoint base URL"
                  className="min-w-56 flex-1 rounded-full border border-line bg-night-900 px-4 py-2 font-mono text-[12.5px] text-moon-100" />
                <button onClick={runLive} disabled={liveBusy} className="rounded-full border border-teal-300 px-5 py-2 font-semibold text-teal-200 disabled:opacity-50">
                  {liveBusy ? 'Classifying live...' : 'Classify live'}
                </button>
              </div>
              {liveMode ? <p className="mt-4 text-small text-teal-200">{liveMode}</p> : null}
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
