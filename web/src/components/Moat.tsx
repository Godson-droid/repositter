import { useEffect, useRef, useState } from 'react'
import { Card, Chip, MicroLabel, SectionHeading } from './ui'

const STAGES = [
  {
    name: 'Repo label semantics',
    metric: 'ruff profile n 142 · question prior 0.3169',
    body: 'The probe item lands in the symptom uncertainty cell, n 26, bug rate 0.6923, question rate 0.2308. Question means what this repo maintainers use it to mean.',
    gap: 'A generic classifier applies one taxonomy to every repo.',
  },
  {
    name: 'Quorum dissent',
    metric: 'majority bug · confidence 0.667',
    body: 'Recorded local proof: Portal, Gemini and Groq voted independently. Portal dissented question and the dissent is preserved. Current hosted quorum is Portal Gemma configured first server side with Gemini fallback; Groq is not hosted.',
    gap: 'A single model verdict hides disagreement.',
  },
  {
    name: 'Quorum deadline',
    metric: '0.25s deadline · tie broken stated',
    body: 'Recorded local proof: delay the Groq leg past the deadline and the vote is recorded as deadline exceeded. The answered votes tie and the result says tie broken.',
    gap: 'A slow router stalls or silently vanishes in a naive fan out.',
  },
  {
    name: 'Secondary proposal',
    metric: 'question held, not promoted',
    body: 'The dissent becomes a held secondary question proposal. Profile evidence does not cross the preregistered bar yet, so bug stays primary.',
    gap: 'A voting only build has nowhere for the losing vote to go.',
  },
  {
    name: 'Chat memory',
    metric: 'verdict, dissent, correction, note recalled',
    body: 'The maintainer corrects the verdict in chat, leaves a note, asks what label is held and asks chat to apply it. Chat recalls everything and refuses the write.',
    gap: 'A report only build makes the maintainer reread.',
  },
  {
    name: 'Correction learning',
    metric: 'question rate 0.2308 to 0.2593',
    body: 'One correction moves the profile rate and promotion stays held. Three consistent corrections cross the bar at 0.3103 and the next similar item promotes.',
    gap: 'Stateless triage relearns nothing from the maintainer.',
  },
  {
    name: 'Approval gate',
    metric: '2 blocked · 1 mock · 1 real landed',
    body: 'Missing and bare approval write nothing. The exact approval string writes once and a second approval is blocked. Separately, one approved real bug label landed on scratch issue 1 on 19 Dec 2026, event 39928911846.',
    gap: 'Autonomy without the hold is a liability.',
  },
  {
    name: 'Benchmark negatives',
    metric: 'v3 0.6889 · v5, v6, v8 published',
    body: 'Preregistered results that failed their decision rules sit beside the wins with the prior default standing. The v8 guard was neutral; the v13 preregistered holdout later confirmed the question intent guard on 160 fresh rows.',
    gap: 'A rival showing only wins asks for trust.',
  },
  {
    name: 'Multi repo probes',
    metric: 'promotes in 1 of 8 recorded profiles',
    body: 'The same item promotes under the ruff profile and is held under seven others, including rust with question prior 0.0. Semantics diverge per repo.',
    gap: 'A single repo demo cannot show that divergence.',
  },
]

export function Moat() {
  const [active, setActive] = useState(0)
  const [playing, setPlaying] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    if (!playing) return
    timer.current = window.setInterval(
      () => setActive((a) => (a + 1) % STAGES.length),
      2200,
    )
    return () => window.clearInterval(timer.current)
  }, [playing])

  const stage = STAGES[active]
  return (
    <section id="moat" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
      <SectionHeading
        eyebrow="The closed loop moat"
        title="One loop, nine stages, current real write proof scoped."
        lede="RepoSitter does not stop at a verdict. The repo profile shapes the quorum, the dissent becomes a held proposal, the maintainer correction teaches the profile, the write stays held until exact approval, and every stage is hash chained so a judge can recompute the evidence offline."
      />
      <Card className="mt-8 p-5 sm:p-7">
        <div className="flex flex-wrap items-center gap-2">
          {STAGES.map((s, i) => (
            <button
              key={s.name}
              onClick={() => { setActive(i); setPlaying(false) }}
              className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                i === active
                  ? 'border-iris-500/50 bg-iris-500/15 text-iris-200'
                  : i < active
                    ? 'border-mint-500/30 bg-mint-500/10 text-mint-300'
                    : 'border-line bg-night-800 text-moon-400 hover:text-moon-200'
              }`}
            >
              {i + 1}. {s.name}
            </button>
          ))}
          <button
            onClick={() => setPlaying((p) => !p)}
            className="ml-auto rounded-full border border-line bg-night-800 px-3 py-1.5 text-xs font-semibold text-moon-200"
          >
            {playing ? 'Pause loop' : 'Play loop'}
          </button>
        </div>
        <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-night-800">
          <div
            className="h-full rounded-full bg-iris-500 transition-all duration-500"
            style={{ width: `${((active + 1) / STAGES.length) * 100}%` }}
          />
        </div>
        <div key={stage.name} className="mt-6 grid gap-6 md:grid-cols-[1fr_320px]">
          <div>
            <MicroLabel className="text-iris-400">
              Stage {active + 1} of {STAGES.length}
            </MicroLabel>
            <h3 className="mt-2 font-display text-2xl font-semibold text-moon-100">
              {stage.name}
            </h3>
            <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-moon-300">
              {stage.body}
            </p>
            <p className="mt-4 text-sm text-amber-300">
              Rival gap: {stage.gap}
            </p>
          </div>
          <div className="rounded-card border border-line bg-night-900/70 p-4">
            <MicroLabel>Measured in the proof</MicroLabel>
            <p className="mt-2 font-mono text-sm text-mint-300">{stage.metric}</p>
            <p className="mt-4 font-mono text-xs leading-relaxed text-moon-400">
              .venv/bin/python scripts/moat_proof.py
              <br />
              runs/moat-closed-loop/proof.json
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Chip tone="amber">recorded Portal vote, labelled</Chip>
              <Chip tone="amber">injected exhibits, labelled</Chip>
              <Chip tone="mint">hash chain verifiable offline</Chip>
            </div>
          </div>
        </div>
        <p className="mt-6 border-t border-line pt-4 text-sm text-moon-400">
          Honesty strip: one approved real write landed in the current 19 Dec 2026 proof on scratch issue 1, separate from the historical November scratch label proof. Guard confirmed on the v13 fresh holdout. Negatives published. Edit any stage claim and
          the evidence hash chain breaks.
        </p>
      </Card>
    </section>
  )
}
