const TONES = {
  indigo: 'bg-brand-50 text-brand-600',
  green: 'bg-emerald-50 text-emerald-600',
  amber: 'bg-amber-50 text-amber-600',
  red: 'bg-red-50 text-red-600',
  slate: 'bg-slate-100 text-slate-600',
}

export default function StatCard({ label, value, icon: Icon, tone = 'indigo', loading = false, hint }) {
  const hasValue = value !== null && value !== undefined

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-slate-500">{label}</p>
          {loading && !hasValue ? (
            <div className="mt-2 h-8 w-16 animate-pulse rounded bg-slate-200 motion-reduce:animate-none" aria-label="Loading" />
          ) : (
            <p className="mt-1 text-3xl font-semibold tracking-tight text-slate-900">
              {hasValue ? (typeof value === 'number' ? value.toLocaleString() : value) : '—'}
            </p>
          )}
          {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
        </div>
        {Icon && (
          <span className={`shrink-0 rounded-lg p-2.5 ${TONES[tone] ?? TONES.indigo}`}>
            <Icon className="h-5 w-5" aria-hidden="true" />
          </span>
        )}
      </div>
    </div>
  )
}