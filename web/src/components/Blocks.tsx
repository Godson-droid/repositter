import { data } from '../lib/data'
import { MicroLabel, SectionHeading } from './ui'

const CARD_OVERRIDES: Record<string, { usage: string; result: string }> = {
  'Real model': {
    usage: 'Historical local route, not hosted: OpenRouter free model cohere/north-mini-code:free was used through a loopback relay in the November shakedown. OpenRouter code is not configured on the current hosted service.',
    result: 'Historical result: native tool calls were reliable then, 1.4 to 5.6 s per request. Current hosted route is Portal Gemma configured first server side with Gemini fallback.',
  },
  'Cortensor Portal gateway': {
    usage: 'Current hosted route: Portal Gemma is configured first server side, with Gemini as hosted hedge fallback. Groq is not hosted and OpenRouter code is not configured.',
    result: 'Usable JSON was measured at max_tokens 512 and 1024; 128 returned empty reasoning. A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false. Earlier dated hosted verdicts were carried by Gemini after Portal was hedged out, capacity failed, or grace exceeded.',
  },
}

export function Blocks() {
  const { buildingBlocks, meta } = data
  return (
    <section id="blocks" className="border-t border-line bg-night-900/60">
      <div className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
        <SectionHeading
          eyebrow="Building blocks"
          title="The OpenMinion surface RepoSitter actually exercises"
          lede="Taken from the tested-blocks table in FINDINGS.md, with the evidence artifact for each claim. Historical local OpenRouter and Groq routes are labelled historical and not hosted; the current hosted route is Portal Gemma configured first server side with Gemini fallback. One honest omission: the task-family scheduler tools did not fit this workflow and were not forced."
        />
        <div className="mt-10 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {buildingBlocks.map((raw) => { const b = { ...raw, ...(CARD_OVERRIDES[raw.block] ?? {}) }; return (
            <article
              key={b.block}
              className="flex flex-col rounded-panel border border-line bg-night-850/90 p-5 shadow-card"
            >
              <h3 className="font-display text-[16px] font-semibold text-moon-100">{b.block}</h3>
              <p className="mt-2 flex-1 text-dense leading-relaxed text-moon-300">{b.usage}</p>
              <p className="mt-3 border-l-2 border-iris-500/60 pl-3 text-dense leading-relaxed text-moon-200">
                {b.result}
              </p>
              <p className="mt-4 border-t border-line pt-3 font-mono text-[11px] leading-relaxed text-moon-500">
                {b.evidence}
              </p>
            </article>
          ) })}
        </div>
        <MicroLabel className="mt-8">
          SDK pinned at {meta.sdk} in requirements.txt. Finding F14 records the older
          documentation and pin drift found during the first build.
        </MicroLabel>
      </div>
    </section>
  )
}
