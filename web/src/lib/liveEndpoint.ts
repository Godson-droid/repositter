// Live endpoint configuration for the dashboard.
//
// Set VITE_REPOSITTER_ENDPOINT at build time to the hosted service base
// URL (for example https://repositter-classify.onrender.com) and the
// classify and chat panels call it live; provider keys stay on that
// service and never enter this page. Unset, the panels keep the recorded
// replay and the local endpoint option exactly as before.
export function normalizeEndpoint(value: unknown): string | null {
  if (typeof value !== 'string' || !value.trim()) return null
  let url: URL
  try {
    url = new URL(value.trim())
  } catch {
    return null
  }
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)
  if (url.protocol !== 'https:' && !(url.protocol === 'http:' && local)) {
    return null
  }
  if (url.username || url.password || url.search || url.hash) return null
  return (url.origin + url.pathname).replace(/\/$/, '')
}

export const configuredLiveEndpoint = normalizeEndpoint(
  import.meta.env.VITE_REPOSITTER_ENDPOINT,
)

export const defaultLiveEndpoint =
  configuredLiveEndpoint ?? 'http://127.0.0.1:8765'

export interface LiveResult {
  status: number
  payload: Record<string, unknown>
}

export async function postLive(
  endpoint: string,
  path: '/classify' | '/quorum' | '/chat' | '/demo/closed-loop',
  body: unknown,
  timeoutMs = 90000,
): Promise<LiveResult> {
  const base = normalizeEndpoint(endpoint)
  if (!base) throw new Error('endpoint must be an https URL or a localhost http URL')
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)
  try {
    const res = await fetch(`${base}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    })
    const text = await res.text()
    let payload: Record<string, unknown>
    try {
      payload = JSON.parse(text) as Record<string, unknown>
    } catch {
      payload = { ok: false, error: 'non_json_response', body: text.slice(0, 300) }
    }
    return { status: res.status, payload }
  } finally {
    window.clearTimeout(timer)
  }
}

export function liveModeLabel(payload: Record<string, unknown>): string {
  if (payload.demo === true || payload.mode === 'demo') {
    return 'Demo mode: no provider key on the service, heuristic only, no model call was made.'
  }
  if (payload.mode === 'live' || payload.live === true) {
    const route = typeof payload.route === 'string' ? payload.route : 'live route'
    return `Live verdict via ${route}; keys stayed on the service.`
  }
  if (payload.ok === false) {
    const message = typeof payload.message === 'string' ? payload.message : 'request failed'
    return `Live endpoint error: ${message}`
  }
  return ''
}

// --- Live-first resolution -------------------------------------------------
// Priority: ?api=<https base> (persisted, ?api=off clears), the build time
// VITE_REPOSITTER_ENDPOINT, then same origin when this dashboard is served
// by the hosted service itself. On GitHub Pages with nothing configured
// the panels stay on recorded replay and say how to attach a service.
export interface ResolvedEndpoint {
  endpoint: string
  source: 'query' | 'stored' | 'configured' | 'same-origin' | 'local-default'
  autoLive: boolean
}

export function resolveLiveEndpoint(): ResolvedEndpoint {
  try {
    const params = new URLSearchParams(window.location.search)
    const api = params.get('api')
    if (api === 'off') {
      window.localStorage.removeItem('repositter-api')
    } else if (api) {
      const normalized = normalizeEndpoint(api)
      if (normalized) {
        window.localStorage.setItem('repositter-api', normalized)
        return { endpoint: normalized, source: 'query', autoLive: true }
      }
    }
    const stored = normalizeEndpoint(
      window.localStorage.getItem('repositter-api') ?? undefined)
    if (stored) return { endpoint: stored, source: 'stored', autoLive: true }
  } catch { /* storage unavailable: fall through */ }
  if (configuredLiveEndpoint) {
    return { endpoint: configuredLiveEndpoint, source: 'configured', autoLive: true }
  }
  const { hostname, port, origin } = window.location
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(hostname)
  if (!local && !hostname.endsWith('github.io')) {
    return { endpoint: origin, source: 'same-origin', autoLive: true }
  }
  if (local && port === '8765') {
    return { endpoint: origin, source: 'same-origin', autoLive: true }
  }
  return {
    endpoint: 'http://127.0.0.1:8765', source: 'local-default',
    autoLive: local,
  }
}

export interface HealthStatus {
  state: 'checking' | 'waking' | 'live' | 'demo' | 'unreachable'
  detail: string
  payload?: Record<string, unknown>
}

/** Poll /health, tolerating a free tier cold start, and report state. */
export async function checkHealth(
  endpoint: string,
  onState?: (status: HealthStatus) => void,
  attempts = 6,
): Promise<HealthStatus> {
  const base = normalizeEndpoint(endpoint)
  if (!base) {
    const status: HealthStatus = { state: 'unreachable', detail: 'endpoint URL is not valid' }
    onState?.(status)
    return status
  }
  for (let attempt = 1; attempt <= attempts; attempt++) {
    onState?.({
      state: attempt === 1 ? 'checking' : 'waking',
      detail: attempt === 1
        ? 'checking live service'
        : `waking live service, attempt ${attempt} of ${attempts} (free tier cold start can take a minute)`,
    })
    try {
      const controller = new AbortController()
      const timer = window.setTimeout(() => controller.abort(), 15000)
      const res = await fetch(`${base}/health`, { signal: controller.signal })
      window.clearTimeout(timer)
      const payload = await res.json() as Record<string, unknown>
      if (res.ok && payload.ok === true) {
        const live = payload.live === true
        const status: HealthStatus = {
          state: live ? 'live' : 'demo',
          detail: live
            ? `live via ${String(payload.primary_route ?? 'configured route')}, fallback ${JSON.stringify(payload.classify_fallback_order ?? [])}`
            : 'service up in demo mode: no provider key configured there yet',
          payload,
        }
        onState?.(status)
        return status
      }
    } catch { /* cold start or unreachable: retry within budget */ }
    if (attempt < attempts) {
      await new Promise((resolve) => window.setTimeout(resolve, 3000))
    }
  }
  const status: HealthStatus = {
    state: 'unreachable',
    detail: 'live service unreachable; recorded replay remains available',
  }
  onState?.(status)
  return status
}
