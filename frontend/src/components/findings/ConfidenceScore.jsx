import { formatConfidence } from '../../utils/formatters'

export default function ConfidenceScore({ score }) {
  if (typeof score !== 'number' || Number.isNaN(score)) return <span className="text-slate-400">—</span>
  const pct = Math.max(0, Math.min(100, score <= 1 ? score * 100 : score))

  return (
    <span className="inline-flex items-center gap-2" title={`Confidence score: ${score}`}>
      <span className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-200" aria-hidden="true">
        <span className="block h-full rounded-full bg-brand-500" style={{ width: `${pct}%` }} />
      </span>
      <span className="text-sm font-medium text-slate-700">{formatConfidence(score)}</span>
    </span>
  )
}