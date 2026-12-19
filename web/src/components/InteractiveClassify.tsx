import { useEffect, useMemo, useState } from 'react'
import { data } from '../lib/data'
import {
  checkHealth,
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
  const [preferPortalCompletion, setPreferPortalCompletion] = useState(false)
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
        prefer_portal_completion: preferPortalCompletion,
      }, 120000)
      setLiveMode(liveModeLabel(payload))
      setLive(JSON.stringify(payload, null, 2))
    } catch (err) {
      setLive(`Hosted live endpoint unreachable from this browser (${String(err)}). The replay above remains the recorded fallback.`)
    } finally { setLiveBusy(false) }
  }

  useEffect(() => {
    if (!resolved.autoLive) {
      setHealth({ state: 'unreachable', detail: 'live service disabled for this page load with ?api=off. Recorded replay below.' })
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
    <section id="interactive" className="mx-auto w-full max-w-7xl scroll-mt-24 overflow-x-clip px-4 py-16 sm:px-6 lg:px-8">
      <SectionHeading
        eyebrow="Live classify, replay as fallback"
        title="Classify a real item live, or paste your own"
        lede="Live first through https://repositter-classify.onrender.com: Portal Gemma is configured first server side, Gemini is the configured hosted fallback, Groq is not hosted and OpenRouter code is not configured, and every attempt is recorded. Portal starts first; Gemini hedges in after 5 seconds if Portal is still pending, first success wins inside 90 seconds, and pending Portal is recorded as hedged out, not success. Portal completion mode instead waits 80 seconds before hedging so a genuine Portal verdict can finish; attribution stays explicit either way. No key lives in this page. Portal timings together: fast dated calls 9.965s smoke 2026-12-18 and 5.68s classify plus 15.933s quorum 2026-12-19 were carried by Gemini; Earlier Portal completion wait attempts on 2026-12-19 were three classify Gemini hedged wins around 65.7 to 66.3s with Portal not achieved, and Portal wait quorum grace exceeded after 70.848s with Portal not counted. A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false. Recorded replay stays available if the service is unreachable."
      />
      <Card className="mt-10 max-w-full overflow-x-clip p-4 sm:p-8">
        <div className="grid min-w-0 gap-8 lg:grid-cols-2">
          <div className="min-w-0 max-w-full">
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
            <label className="mt-6 flex cursor-pointer items-start gap-3 rounded-panel border border-line bg-night-900 p-4 text-small text-moon-300">
              <input type="checkbox" checked={preferPortalCompletion} onChange={(e) => setPreferPortalCompletion(e.target.checked)} className="mt-1 h-4 w-4 shrink-0 accent-teal-300" />
              <span><strong className="text-moon-100">Wait for Portal completion.</strong> Delays the Gemini hedge to 80 seconds and starts Portal at 768 tokens with an 88 second provider timeout inside the 90 second ceiling. This can take longer and still does not guarantee Portal capacity; the attempt ledger records the actual winner.</span>
            </label>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
              <button onClick={runLive} disabled={liveBusy} className="w-full rounded-full bg-teal-300 px-6 py-3 font-semibold text-night-950 disabled:opacity-50 sm:w-auto">
                {liveBusy ? 'Classifying live...' : 'Classify live'}
              </button>
              <button onClick={() => setStep(0)} className="w-full rounded-full border border-line px-6 py-3 font-semibold text-moon-100 sm:w-auto">
                Run classify route replay
              </button>
            </div>
            <div className="mt-8">
              <MicroLabel>Live endpoint</MicroLabel>
              <p className="mt-2 break-words text-small text-moon-500 [overflow-wrap:anywhere]">Default endpoint is the hosted service. No key lives in this page; provider keys stay in the service environment. You can point this field at a local endpoint instead, for example http://127.0.0.1:8765 from python3 scripts/classify_server.py --port 8765. The replay above remains the recorded fallback.</p>
              <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
                <input value={endpoint} onChange={(e) => setEndpoint(e.target.value)} aria-label="Classify endpoint base URL"
                  className="w-full min-w-0 flex-1 rounded-full border border-line bg-night-900 px-4 py-2 font-mono text-[12.5px] text-moon-100" />
                <button onClick={runLive} disabled={liveBusy} className="w-full rounded-full border border-teal-300 px-5 py-2 font-semibold text-teal-200 disabled:opacity-50 sm:w-auto">
                  {liveBusy ? 'Classifying live...' : 'Classify live'}
                </button>
              </div>
              {liveMode ? <p className="mt-4 text-small text-teal-200">{liveMode}</p> : null}
              {live ? <pre className="mt-4 max-h-80 max-w-full overflow-auto whitespace-pre-wrap break-all rounded-panel bg-night-950 p-4 font-mono text-[12px] leading-relaxed text-teal-200 sm:p-5">{live}</pre> : null}
            </div>
          </div>
          <div className="min-w-0 max-w-full">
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
                <pre className="mt-4 max-w-full overflow-auto whitespace-pre-wrap break-all rounded-panel bg-night-950 p-4 font-mono text-[12.5px] leading-relaxed text-teal-200 sm:p-5">{verdict}</pre>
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
