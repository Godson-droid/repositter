import { useRef, useState } from 'react'
import { Card, MicroLabel, SectionHeading } from './ui'
import { liveModeLabel, postLive, resolveLiveEndpoint } from '../lib/liveEndpoint'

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
  [/benchmark|accuracy/, 'Benchmark: 90 labelled closed issues frozen before the run, v2 preregistered ensemble 70.0% accuracy (63 of 90) against a 52.2% keyword baseline, up from v1 68.9%. Feature recall rose 40.0% to 45.0% and remains the published weak spot. V3 boundary adjudication published as a negative result at 68.9%, v2 rubric stays base with v4 taxonomy promotion default. V4 repo taxonomy profile learned from disjoint maintainer history promotes the secondary category only on profile evidence: frozen accuracy 81.1 percent, feature recall 95.0 percent, docs recall 56.7 percent, ten promotions all helped; fresh holdout in new repositories 48.5 percent base and v4 with zero promotions, question recall 20.0 percent and docs recall 40.0 percent stated weak. V5 docs and question intent, preregistered in docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch, ran a larger fresh holdout of 75 closed issues in six new repositories, disjoint from every prior scored and profile number, with larger surface taxonomy profiles scanned from 1000 recent closed issues per repository. Result published regardless: 53.3 percent (40 of 75) against 41.3 percent keyword baseline, docs recall 61.5 percent up from v4 holdout 40.0 percent, question recall 9.5 percent down from 20.0 percent, mean latency 5.957s and p95 15.71s against v4 holdout 25.739s and 93.224s, 17 free tier errors counted wrong, one gated adjudication, zero profile promotions because question surface profiles were too small and docs surface profiles were bug dominated. Decision rule failed on question recall, so v5 is a mixed negative result and the prior default stands. V6 symptom stated maintainer question, preregistered before any v6 fetch, learned larger disjoint symptom taxonomy profiles from 2000 recent closed issues per repository and ran a fresh holdout of 56 issues in new repositories. Profiles showed symptom stated history is bug dominated, four promotions fired, one helped and three hurt, and free tier caps across Gemini, Groq and OpenRouter left the later completion pass at 33 of 56 rows completed with 23 errors counted wrong, accuracy 35.7 percent and question recall 8.3 percent on that proof. V6 is an infrastructure blocked negative result, question recall 9.5 percent from v5 is not fixed, docs 61.5 percent and latency improvement from v5 stand, prior default stands, rerun resumes error rows only. V7 question recall 43.3 percent, secondary 73.3 percent. V8 fresh guard confirmation neutral across 103 rows in 16 fresh repositories, guard never fired and remained unconfirmed at that time. V13 guard confirmation on 160 fresh rows: guard on 89 of 160 (55.6 percent), guard off 86, prior default 83, keyword 82, question hits 11 of 20, false positives down from 22 to 17, guard confirmed.'],
  [/approve|apply|label|gate|write/, 'Every GitHub write is held at the approval gate. Chat cannot approve or execute a write; it explains what is held and what approval would do.'],
  [/why|dissent|consensus/, 'Consensus is the majority router vote. Dissent and router failures are preserved per item, never averaged away. Item 1 kept its Gemini 503 in the proof.'],
  [/route|portal|quorum|router/, 'Current hosted quorum configures Portal Gemma first server side with Gemini fallback; Groq is not hosted and OpenRouter code is not configured. The recorded local run below used Gemini and Groq with no Portal key present, stated plainly. A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false.'],
  [/finding|upstream/, '22 numbered findings: F9 is the maintainer confirmed finding through merged fix PR 815 for issue 805; 5 filed upstream without maintainer confirmation (invented tool mechanism component of compound F19 issue 1230, F2 issue 1275, F7 issue 1280, F4 and F8 issue 1281, and F16 issue 1304 only), 14 self reported, 2 historical. F1 duplicates existing issue 1157 and is not confirmed; issue 1230 replied with redacted evidence; issue 1280 covers memory key canonicalization; issue 1281 covers telemetry response shape and internal call stats; F2 issue 1275 narrowed after maintainer review: repository qualified skill list exposes the pending skill on 0.1.27, broad list invisibility withdrawn; remaining gap is default list and versionless lookup returning no skills or NOT_FOUND without pointing to that view or admission.'],
]

export function QuorumChat() {
  const [selected, setSelected] = useState(0)
  const [messages, setMessages] = useState<{ role: string; text: string }[]>([
    { role: 'assistant', text: 'Ask about the benchmark, the approval gate, the routes, or why a verdict won. Live when the service is attached, recorded replay otherwise. No key in your browser.' },
  ])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [resolved] = useState(resolveLiveEndpoint)
  const [quorumBusy, setQuorumBusy] = useState(false)
  const [quorumLive, setQuorumLive] = useState('')
  const [quorumMode, setQuorumMode] = useState('')
  const history = useRef<Record<string, unknown>[]>([])
  const item = ITEMS[selected]

  function replayAnswer(text: string) {
    const hit = ANSWERS.find(([pattern]) => pattern.test(text.toLowerCase()))
    return hit ? hit[1] : 'Ask about the benchmark, approval gate, routes, findings, or why a verdict won.'
  }

  async function send() {
    const text = draft.trim()
    if (!text || busy) return
    setDraft('')
    if (!resolved.autoLive) {
      setMessages((m) => [...m,
        { role: 'maintainer', text },
        { role: 'assistant', text: replayAnswer(text) }])
      return
    }
    setBusy(true)
    setMessages((m) => [...m, { role: 'maintainer', text }])
    try {
      const { payload } = await postLive(resolved.endpoint, '/chat', {
        message: text, history: history.current,
      })
      const reply = typeof payload.reply === 'string'
        ? payload.reply
        : (typeof payload.message === 'string' ? payload.message : 'Live chat returned no reply.')
      const turn: Record<string, unknown> = {}
      for (const key of ['verdict', 'correction', 'note']) {
        if (payload[key] !== undefined) turn[key] = payload[key]
      }
      if (Object.keys(turn).length) history.current = [...history.current, turn].slice(-50)
      setMessages((m) => [...m, { role: 'assistant', text: reply }])
    } catch {
      setMessages((m) => [...m, {
        role: 'assistant',
        text: `Live endpoint unreachable; recorded replay answer: ${replayAnswer(text)}`,
      }])
    } finally { setBusy(false) }
  }

  async function runQuorum() {
    if (quorumBusy) return
    setQuorumBusy(true); setQuorumLive(''); setQuorumMode('')
    try {
      const { payload } = await postLive(resolved.endpoint, '/quorum', {
        repo: 'openminion/openminion', number: 0, kind: 'issue',
        title: item.title, body: '',
      }, 120000)
      setQuorumMode(liveModeLabel(payload) ||
        `Live quorum: ${String(payload.consensus_category ?? '')} (${String(payload.agreement ?? '')})`)
      setQuorumLive(JSON.stringify(payload, null, 2))
      if (payload.ok === true) {
        history.current = [...history.current, { verdict: payload }].slice(-50)
      }
    } catch (err) {
      setQuorumLive(`Live quorum unreachable from this browser (${String(err)}). The recorded votes remain the proof.`)
    } finally { setQuorumBusy(false) }
  }

  return (
    <section id="quorum" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
      <SectionHeading
        eyebrow="Multi router quorum and maintainer chat"
        title="Routers vote, dissent stays, maintainers can ask"
        lede="Recorded run below: Gemini and Groq voted concurrently on four items, three unanimous, one Gemini 503 absorbed with the failure kept in proof. Live quorum and chat now call https://repositter-classify.onrender.com by default: Portal Gemma configured first server side, Gemini hosted fallback, Groq not hosted, OpenRouter code not configured, dissent and failed votes preserved. Quorum is capped at 90 seconds with a 15 second grace after the first answered vote, dissent and deadline failures kept; recorded votes remain the fallback proof. No key is exposed here." 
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
          <button onClick={runQuorum} disabled={quorumBusy}
            className="mt-6 rounded-full bg-teal-300 px-6 py-3 font-semibold text-night-950 disabled:opacity-50">
            {quorumBusy ? 'Voting live...' : 'Run quorum live'}
          </button>
          {quorumMode ? <p className="mt-4 text-small text-teal-200">{quorumMode}</p> : null}
          {quorumLive ? <pre className="mt-4 max-h-80 overflow-auto rounded-panel bg-night-950 p-5 font-mono text-[12px] leading-relaxed text-teal-200">{quorumLive}</pre> : null}
          <p className="mt-6 text-small text-moon-500">Recorded proof votes for this item:</p>
          <div className="mt-3 space-y-3">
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
            <button onClick={send} disabled={busy} className="rounded-full bg-teal-300 px-6 py-3 font-semibold text-night-950 disabled:opacity-50">{busy ? 'Asking...' : 'Ask'}</button>
          </div>
        </Card>
      </div>
    </section>
  )
}
