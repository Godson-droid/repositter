import { data } from '../lib/data'
import { MicroLabel } from './ui'

export function Stats() {
  const { stats } = data
  // Published committed relay log figure; local regeneration can include later calls.
  const publishedRelayRequests = 624
  const publishedRelayAvgSeconds = '17.96'
  const publishedRelayWindow = 'Full committed relay log, 15 Nov 2026 to 18 Dec 2026 UTC'
  const cells = [
    {
      label: 'Items scanned',
      value: String(stats.itemsScanned),
      note: 'Open issues and PRs fetched from the target repo in the latest scan',
    },
    {
      label: 'Items triaged',
      value: String(stats.itemsTriaged),
      note: 'Typed reports saved as run artifacts, validated against the schema',
    },
    {
      label: 'Memory records',
      value: String(stats.memoryRecords),
      note: 'Persistent fact records the next run reads back to skip finished work',
    },
    {
      label: 'Findings documented',
      value: String(stats.findingsCount),
      note: 'F9 is the maintainer confirmed finding; F1 duplicates issue 1157 and is not confirmed — see F1 to F22 below',
    },
  ]
  return (
    <section className="border-y border-line bg-night-900">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid grid-cols-2 gap-x-6 gap-y-10 lg:grid-cols-5">
          {cells.map((c) => (
            <div key={c.label}>
              <MicroLabel>{c.label}</MicroLabel>
              <p className="tnum mt-2 font-display text-display-lg font-semibold text-moon-100">
                {c.value}
              </p>
              <p className="mt-2 max-w-[26ch] text-small leading-relaxed text-moon-400">{c.note}</p>
            </div>
          ))}
          <div>
            <MicroLabel>Model requests logged, full window</MicroLabel>
            <p className="tnum mt-2 font-display text-display-lg font-semibold text-moon-100">
              {publishedRelayRequests}
              <span className="ml-1.5 text-[19px] font-medium text-moon-500">total</span>
            </p>
            <p className="mt-2 max-w-[26ch] text-small leading-relaxed text-moon-400">
              {publishedRelayWindow}: 624 chat completions across the whole window, averaging{' '}
              {publishedRelayAvgSeconds}s, failures preserved. Separately, the historical
              OpenRouter free tier cap was {stats.dailyCap} requests per day. On a free tier, the
              budget is real (finding F8).
            </p>
          </div>
        </div>
      </div>
      <p className="mt-6 text-center text-sm text-slate-300">653 collected tests passing from 372 test functions · evidence verifier 28/28 · live probes 108/108 across 9 clusters · closed loop moat integrated · <a className="underline" href="https://youtu.be/sZb9w1C5e04">final demo video</a> · <a className="underline" href="https://testnet.explorer.nervos.org/transaction/0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa">CKB testnet anchor tx</a> (testnet only, not mainnet, not Aevum).</p>
      <p className="mt-6 text-center text-sm text-slate-300">Benchmark (frozen expanded 90 labelled closed issues from four repositories, frozen before the run): v2 ensemble 70.0%; preregistered v3 negative at 68.9% with feature recall unchanged at 45.0%; v4 taxonomy 81.1% accuracy (73/90), feature recall 95.0% (19/20); untouched 33-item holdout 48.5% (16/33); multi-repo scan 25 + 25, live classify endpoint, 653 collected tests passing from 372 test functions. v5 larger holdout docs recall 61.5%, question recall 9.5%, mean latency 5.957s, mixed negative; v6 symptom profiles bug-dominated, blocked first, later completed 33 of 56 with 23 errors remaining and question recall 8.3% on that proof, negative published; v7 question bundle question recall 43.3% (13/30), secondary 73.3% (22/30), preregistered docs 33.3% (4/12) failed the docs guard, exploratory docs-guard amendment accuracy 50.0% (27/54), docs 66.7% (8/12), fresh confirmation then required. V8 fresh guard confirmation neutral across 103 rows in 16 fresh repositories, guard never fired. V12 fresh deterministic holdout yielded 21 rows, signal 38.1% against 42.9% keyword, primary question recall 0.0%, secondary capture 66.7%, negative published. V13 guard confirmation on 160 fresh rows across 16 repositories: guard on 55.6% (89 of 160), guard off 53.8%, prior default 51.9%, keyword 51.3%, question recall 55.0% (11 of 20), question false positives down from 22 to 17, guard confirmed by the preregistered rule. <a className="underline" href="https://github.com/Godson-droid/repositter/blob/main/docs/BENCHMARK.md">docs/BENCHMARK.md</a></p>
      <p className="mt-6 text-center text-sm text-slate-300">Portal timings together: fast dated calls were 9.965s classify smoke on 18 Dec 2026 and 5.68s classify plus 15.933s quorum on 19 Dec 2026, carried by Gemini. Earlier Portal completion wait attempts on 19 Dec were three classify Gemini hedged wins around 65.7 to 66.3s with Portal not achieved, and Portal wait quorum grace exceeded after 70.848s with Portal not counted. A genuine hosted Portal completion landed on 19 Dec 2026: request 585f82e266c04223, winner portal-gemma, 71.753 seconds, completion chatcmpl-889, Gemini not started and fallback false.</p><p className="mt-6 text-center text-sm text-slate-300">Tonight update: two fix PRs submitted separately, 1282 and 1305. Counted Portal quorum vote request 2c141e3a7e234115, Portal docs 64.888s, chatcmpl-946, Gemini 503, single agreement. Installable package repositter 0.2.0 with five minute quickstart. Two external user runs by Pax and Samuel, pricing untested.</p>
    </section>
  )
}
