import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BarChart3 } from 'lucide-react'
import ChartCard from './ChartCard'
import EmptyState from '../common/EmptyState'
import Loader from '../common/Loader'
import { CATEGORIES } from '../../utils/constants'
import { labelFor } from '../../utils/formatters'

/**
 * byCategory: { [category]: count } built from findings the API returned.
 * note: text explaining what the counts cover (e.g. "Counted for 11 of 11 listings").
 */
export default function FindingsChart({ byCategory = {}, loading = false, note }) {
  const keys = Array.from(new Set([...Object.keys(CATEGORIES), ...Object.keys(byCategory)]))
  const data = keys.map((key) => ({
    key,
    label: labelFor(CATEGORIES, key),
    count: byCategory[key] ?? 0,
  }))
  const total = data.reduce((sum, d) => sum + d.count, 0)
  const summary = data.map((d) => `${d.label} ${d.count}`).join(', ')

  return (
    <ChartCard title="Findings by Category" subtitle="Number of findings in each category" footer={note}>
      {loading && total === 0 ? (
        <Loader label="Counting findings…" block />
      ) : total === 0 ? (
        <EmptyState
          icon={BarChart3}
          title="No findings to chart"
          description="Findings appear here once listings have been checked."
          className="border-0 py-8"
        />
      ) : (
        <div role="img" aria-label={`Findings by category: ${summary}`} className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
              <CartesianGrid horizontal={false} stroke="#e2e8f0" />
              <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} />
              <YAxis
                type="category"
                dataKey="label"
                width={150}
                tick={{ fontSize: 12, fill: '#334155' }}
                tickLine={false}
              />
              <Tooltip cursor={{ fill: '#f1f5f9' }} formatter={(value) => [value, 'Findings']} />
              <Bar dataKey="count" fill="#4f46e5" radius={[0, 4, 4, 0]} maxBarSize={22} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  )
}