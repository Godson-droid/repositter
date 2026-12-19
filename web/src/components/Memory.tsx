import { data, shortId } from '../lib/data'
import { Card, Chip, MicroLabel, SectionHeading } from './ui'

export function Memory() {
  const { memory, doctor, relay } = data
  // Published committed relay window; local data regeneration includes later calls.
  const publishedRelay = { requests: 624, avgSeconds: '17.96', window: 'Full committed relay log, 15 Nov 2026 to 18 Dec 2026 UTC' }
  return (
    <section id="memory" className="border-t border-line bg-night-900/60">
      <div className="mx-auto max-w-7xl scroll-mt-24 px-4 py-16 sm:px-6 lg:px-8">
        <SectionHeading
          eyebrow="Memory registry"
          title="What the sitter remembers"
          lede="RepoSitter’s cross-run state lives in the SDK’s persistent memory — not in a session, not in a file the agent rereads by hand. Two separate records: run 00 recorded issue 759 on 15 Nov 2026 and a later probe scan skipped it as already triaged; the store dump below was queried on 16 Dec 2026 and holds the later PR 1202 record, the November records having been soft deleted by confidence decay."
        />

        <div className="mt-10 grid gap-6 lg:grid-cols-5">
          <div className="flex flex-col gap-4 lg:col-span-3">
            {memory.records.map((rec) => (
              <Card key={rec.id} className="p-6">
                <div className="flex flex-wrap items-center gap-2">
                  <Chip tone="iris">{rec.type}</Chip>
                  <Chip tone="moon">{rec.scope}</Chip>
                  <span className="ml-auto font-mono text-[11.5px] text-moon-500">
                    id {shortId(rec.id, 10)}
                  </span>
                </div>
                <p className="mt-4 font-mono text-[13px] leading-relaxed text-moon-100">{rec.key}</p>
                <p className="mt-2 text-dense leading-relaxed text-moon-300">{rec.content}</p>
                <p className="mt-4 border-t border-line pt-3 text-small leading-relaxed text-moon-500">
                  This PR 1202 record was written on 16 Dec 2026 (record proof run) and read back
                  in the store dump queried the same day. It is a different record from run 00’s
                  15 Nov 2026 issue 759 record (key{' '}
                  <span className="font-mono">fact:triaged_openminion_openminion_759</span>), which a
                  later probe scan found in a fresh session and skipped as already triaged. One
                  quirk from that November write: the SDK silently slugified the requested key (
                  <span className="font-mono">triaged:openminion/openminion#759</span> became the
                  stored 759 key). That is finding F7.
                </p>
              </Card>
            ))}
            <p className="font-mono text-[11.5px] text-moon-500">
              store: {memory.store} · dump: runs/diagnostics/memory-records.txt
            </p>
          </div>

          <div className="flex flex-col gap-6 lg:col-span-2">
            <Card className="p-6">
              <div className="flex items-baseline justify-between">
                <MicroLabel>Diagnostics — openminion doctor</MicroLabel>
                <span className="tnum font-mono text-[12px] text-moon-400">
                  <span className="text-mint-400">{doctor.ok} OK</span> ·{' '}
                  <span className="text-amber-400">{doctor.warn} WARN</span>
                </span>
              </div>
              <div className="mt-4 space-y-3">
                {doctor.warns.map((w) => (
                  <div key={w.name} className="rounded-panel border border-line bg-night-900 px-4 py-3">
                    <p className="font-mono text-[12px] text-amber-300">{w.name}</p>
                    <p className="mt-1 text-small leading-relaxed text-moon-400">{w.detail}</p>
                  </div>
                ))}
              </div>
              <p className="mt-4 text-small leading-relaxed text-moon-500">
                All {doctor.total} checks are committed at runs/diagnostics/doctor.txt, warnings
                included. Doctor earned its keep during the build — see the diagnostics row in the
                building blocks.
              </p>
            </Card>

            <Card className="p-6">
              <MicroLabel>Historical local relay — a counted budget, not hosted</MicroLabel>
              <dl className="mt-4 grid grid-cols-3 gap-4">
                <div>
                  <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-moon-500">
                    Requests
                  </dt>
                  <dd className="tnum mt-1 font-display text-[26px] font-semibold text-moon-100">
                    {publishedRelay.requests}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-moon-500">
                    Avg latency
                  </dt>
                  <dd className="tnum mt-1 font-display text-[26px] font-semibold text-moon-100">
                    {publishedRelay.avgSeconds}s
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-moon-500">
                    Failures
                  </dt>
                  <dd className="tnum mt-1 font-display text-[26px] font-semibold text-moon-100">
                    {relay.allOk ? '0' : '—'}
                  </dd>
                </div>
              </dl>
              <p className="mt-4 text-small leading-relaxed text-moon-500">
                {publishedRelay.window}: 624 is the full window total, not a daily count. Historical
                local routes, not hosted: the November shakedown forwarded through a loopback relay
                to OpenRouter running cohere/north-mini-code:free, attaching the credential at the
                boundary; later local runs used Groq running openai/gpt-oss-120b. OpenRouter never
                ran gpt-oss here and Groq never ran cohere. This is not the current hosted route,
                which configures Portal Gemma first server side with Gemini fallback; Groq is not
                hosted and OpenRouter code is not configured there. The log is the audit trail
                behind finding F8’s request economics.
              </p>
            </Card>
          </div>
        </div>
      </div>
    </section>
  )
}
