import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Activity } from 'lucide-react'
import ChartCard from './ChartCard'
import EmptyState from '../common/EmptyState'

// 'YYYY-MM-DD' (local day key) -> "Nov 30"
function formatDay(key) {
  const [y, m, d] = String(key).split('-').map(Number)
  if (!y || !m || !d) return key
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(new Date(y, m - 1, d))
}

/** data: [{ date: 'YYYY-MM-DD', count }] built from listing created_at values. */
export default function ActivityChart({ data = [], loadedListings = 0, truncated = false }) {
  const chartData = data.map((d) => ({ ...d, label: formatDay(d.date) }))
  const total = chartData.reduce((sum, d) => sum + d.count, 0)

  const footer = truncated
    ? `Based on the ${loadedListings} most recent listings.`
    : `Based on the created time of all ${loadedListings} listings.`

  return (
    <ChartCard
      title="Recent QC Activity"
      subtitle={`Listings checked per day, last ${data.length || 14} days`}
      footer={footer}
    >
      {total === 0 ? (
        <EmptyState
          icon={Activity}
          title="No recent activity"
          description="No listings were checked in this period."
          className="border-0 py-8"
        />
      ) : (
        <div
          role="img"
          aria-label={`Listings checked per day. Total in period: ${total}`}
          className="h-64 w-full"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 4, right: 8, bottom: 4, left: -16 }}>
              <CartesianGrid vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} interval="preserveStartEnd" />
              <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} tickLine={false} axisLine={false} />
              <Tooltip cursor={{ fill: '#f1f5f9' }} formatter={(value) => [value, 'Listings']} />
              <Bar dataKey="count" fill="#6366f1" radius={[4, 4, 0, 0]} maxBarSize={28} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  )
}