// Backend connection indicator. `connection` and `health` come from useHealth().
const STATES = {
  checking: { dot: 'bg-slate-400 animate-pulse', text: 'text-slate-600', label: 'Checking backend…', short: 'Checking' },
  online: { dot: 'bg-emerald-500', text: 'text-emerald-700', label: 'Backend online', short: 'Online' },
  degraded: { dot: 'bg-amber-500', text: 'text-amber-700', label: 'Backend degraded', short: 'Degraded' },
  offline: { dot: 'bg-red-500', text: 'text-red-700', label: 'Backend offline', short: 'Offline' },
}

function detailText(connection, health) {
  if (connection === 'offline') return 'Click to retry'
  if (!health) return null
  const parts = []
  if (connection === 'degraded') parts.push(`Database: ${health.database ?? 'unknown'}`)
  if (health.version) parts.push(`v${health.version}`)
  if (health.mockAi === true) parts.push('Mock AI')
  return parts.join(' · ') || null
}

export default function ConnectionStatus({ connection = 'checking', health, onRefresh, compact = false }) {
  const state = STATES[connection] ?? STATES.checking

  if (compact) {
    return (
      <span
        role="status"
        className={`inline-flex items-center gap-2 text-xs font-medium ${state.text}`}
        title={state.label}
      >
        <span className={`h-2 w-2 rounded-full ${state.dot}`} aria-hidden="true" />
        <span className="sr-only sm:not-sr-only">{state.short}</span>
      </span>
    )
  }

  const detail = detailText(connection, health)
  const Wrapper = onRefresh ? 'button' : 'div'
  const wrapperProps = onRefresh ? { type: 'button', onClick: onRefresh, title: 'Re-check backend connection' } : {}

  return (
    <Wrapper
      {...wrapperProps}
      className={`flex w-full items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-left ${
        onRefresh ? 'cursor-pointer hover:bg-slate-100' : ''
      }`}
    >
      <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${state.dot}`} aria-hidden="true" />
      <span className="min-w-0" role="status" aria-live="polite">
        <span className={`block text-sm font-medium ${state.text}`}>{state.label}</span>
        {detail && <span className="block truncate text-xs text-slate-500">{detail}</span>}
      </span>
    </Wrapper>
  )
}