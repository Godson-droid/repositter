import { useState } from 'react'
import { Card, MicroLabel, SectionHeading } from './ui'
import { liveModeLabel, postLive, resolveLiveEndpoint } from '../lib/liveEndpoint'

const GAPS: [string, string][] = [
  ['Repo label semantics profile', 'Verdicts conditioned on how this repository maintainers label each surface cell. A generic classifier has no repo memory.'],
  ['Hosted Portal and Gemini quorum', 'Portal Gemma is configured first server side and Gemini is the hosted fallback under one deadline; dissent and failures stay visible. Groq votes in the recorded local proof are historical and Groq is not hosted.'],
  ['Secondary taxonomy', 'Boundary issues carry a second category, so docs titled enhancements are not forced into one wrong label.'],
  ['Correction learning', 'A maintainer correction updates the profile cell in the open, before and after counts shown. Static demos learn nothing.'],
  ['Approval gate', 'Proposed labels are held with zero GitHub writes until a human approves. Chat cannot execute a write.'],
  ['Verifier hashes', 'A SHA256 over the canonical result core lets a judge recompute and check nothing was edited after the run.'],
  ['Chat memory', 'Chat explains the verdict and recalls the correction later, grounded in the votes, not free form text.'],
]

export function ClosedLoop() {
  const [resolved] = useState(resolveLiveEndpoint)
  const [title, setTitle] = useState('Docs: add polling example for webhook retries')
  const [body, setBody] = useState('Documentation example needed, and support for retry behaviour is unclear.')
  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState('')
  const [result, setResult] = useState('')

  async function run() {
    if (busy) return
    setBusy(true); setResult(''); setMode('')
    try {
      const { payload } = await postLive(resolved.endpoint, '/demo/closed-loop', {
        repo: 'openminion/openminion', number: 0, kind: 'issue',
        title, body,
      }, 120000)
      setMode(liveModeLabel(payload) ||
        `Closed loop: ${String(payload.consensus_category ?? '')} with secondary ${String(payload.secondary_category ?? 'none')}, gate held, hash ${String((payload.hashes as Record<string, unknown> | undefined)?.closed_loop_core_sha256 ?? '').slice(0, 16)}`)
      setResult(JSON.stringify(payload, null, 2))
    } catch (err) {
      setResult(`Closed loop service unreachable from this browser (${String(err)}). The hosted default is https://repositter-classify.onrender.com; the feature gaps below state what the live flow proves and recorded proof remains in the repo.`)
    } finally { setBusy(false) }
  }

  return (
    <section id="closed-loop" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
      <SectionHeading
        eyebrow="Closed loop moat demo"
        title="Profile, quorum, correction, gate and hash in one run"
        lede="One live flow rivals do not close, running by default on https://repositter-classify.onrender.com: repo label semantics profile, Portal Gemma configured first server side and Gemini fallback quorum, with a genuine hosted Portal completion landed 19 Dec 2026 and dissent and deadline, secondary taxonomy, correction learning that updates the profile, approval gate with zero writes, verifier hashes, and chat memory that recalls the correction. The live quorum leg is capped at 90 seconds with a 15 second grace after the first answered vote."
      />
      <Card className="mt-10 p-6 sm:p-8">
        <div className="grid gap-8 lg:grid-cols-2">
          <div>
            <MicroLabel>Run the closed loop</MicroLabel>
            <div className="mt-4 space-y-3">
              <input value={title} onChange={(e) => setTitle(e.target.value)}
                aria-label="Closed loop issue title"
                className="w-full rounded-panel border border-line bg-night-900 px-4 py-3 text-dense text-moon-100" />
              <textarea value={body} onChange={(e) => setBody(e.target.value)}
                aria-label="Closed loop issue body" rows={3}
                className="w-full rounded-panel border border-line bg-night-900 px-4 py-3 text-dense text-moon-100" />
              <button onClick={run} disabled={busy}
                className="rounded-full bg-teal-300 px-6 py-3 font-semibold text-night-950 disabled:opacity-50">
                {busy ? 'Running closed loop...' : 'Run closed loop live'}
              </button>
            </div>
            {mode ? <p className="mt-4 text-small text-teal-200">{mode}</p> : null}
            {result ? <pre className="mt-4 max-h-96 overflow-auto rounded-panel bg-night-950 p-5 font-mono text-[12px] leading-relaxed text-teal-200">{result}</pre> : null}
          </div>
          <div>
            <MicroLabel>What each feature closes</MicroLabel>
            <ul className="mt-4 space-y-3">
              {GAPS.map(([feature, gap]) => (
                <li key={feature} className="rounded-panel border border-line bg-night-900 p-4">
                  <span className="block font-medium text-moon-100">{feature}</span>
                  <span className="mt-1 block text-small text-moon-400">{gap}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </Card>
    </section>
  )
}
