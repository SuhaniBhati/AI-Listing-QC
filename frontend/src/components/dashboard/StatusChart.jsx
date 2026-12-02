import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { PieChart as PieIcon } from 'lucide-react'
import ChartCard from './ChartCard'
import EmptyState from '../common/EmptyState'
import { QC_STATUSES } from '../../utils/constants'

const COLORS = {
  blocked: '#dc2626',
  manual_review: '#f59e0b',
  ready_to_publish: '#10b981',
  pending: '#94a3b8',
  other: '#cbd5e1',
}

const ORDER = ['blocked', 'manual_review', 'ready_to_publish', 'pending', 'other']

/**
 * counts: { blocked, manual_review, ready_to_publish, pending, other } from useDashboardStats.
 * Status values come from the backend; this component only displays them.
 */
export default function StatusChart({ counts = {}, loadedListings = 0, truncated = false, totalListings }) {
  const data = ORDER.map((key) => ({
    key,
    label: key === 'other' ? 'Other' : QC_STATUSES[key],
    value: counts[key] ?? 0,
    color: COLORS[key],
  })).filter((d) => d.value > 0)

  const total = data.reduce((sum, d) => sum + d.value, 0)
  const summary = data.map((d) => `${d.label} ${d.value}`).join(', ')

  const footer = truncated
    ? `Based on the ${loadedListings} most recent of ${totalListings} listings (not all pages were loaded).`
    : `Based on all ${loadedListings} listings.`

  return (
    <ChartCard title="Listings by Publishing Status" subtitle="Status as calculated by the backend" footer={total > 0 ? footer : undefined}>
      {total === 0 ? (
        <EmptyState
          icon={PieIcon}
          title="No listings yet"
          description="Run a QC check to see the status breakdown."
          className="border-0 py-8"
        />
      ) : (
        <div className="flex flex-col items-center gap-4 sm:flex-row">
          <div
            role="img"
            aria-label={`Listings by publishing status: ${summary}`}
            className="relative h-52 w-52 shrink-0"
          >
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data} dataKey="value" nameKey="label" innerRadius={62} outerRadius={92} paddingAngle={2} stroke="none">
                  {data.map((d) => (
                    <Cell key={d.key} fill={d.color} />
                  ))}
                </Pie>
                <Tooltip formatter={(value, name) => [value, name]} />
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-2xl font-semibold text-slate-900">{total}</span>
              <span className="text-xs text-slate-500">listings</span>
            </div>
          </div>

          <ul className="w-full space-y-2">
            {data.map((d) => (
              <li key={d.key} className="flex items-center justify-between gap-3 text-sm">
                <span className="flex items-center gap-2 text-slate-700">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: d.color }} aria-hidden="true" />
                  {d.label}
                </span>
                <span className="font-medium text-slate-900">{d.value}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </ChartCard>
  )
}