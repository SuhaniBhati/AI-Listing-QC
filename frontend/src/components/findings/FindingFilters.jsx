import { useId } from 'react'
import { FilterX } from 'lucide-react'
import Button from '../common/Button'
import { CATEGORIES, REVIEW_STATUSES, SEVERITIES } from '../../utils/constants'

const toOptions = (map) => Object.entries(map).map(([value, label]) => ({ value, label }))

const VERIFICATION_OPTIONS = [
  { value: 'true', label: 'Verified' },
  { value: 'false', label: 'Unverified' },
]

function FilterSelect({ label, value, onChange, options, disabled }) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-slate-600">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        className="h-9 w-full cursor-pointer rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <option value="">All</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}

/**
 * Controlled by useFindings(): filters = { category, severity, reviewStatus, isVerified }.
 * isVerified is true | false | '' in state; the select works with 'true' | 'false' | ''.
 * Only selected filters are sent to the API (handled in the service layer).
 */
export default function FindingFilters({ filters, onChange, onReset, hasActiveFilters, resultCount, disabled = false }) {
  const verifiedValue = filters.isVerified === true ? 'true' : filters.isVerified === false ? 'false' : ''

  return (
    <div className="px-5 py-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FilterSelect label="Category" value={filters.category} onChange={(v) => onChange('category', v)} options={toOptions(CATEGORIES)} disabled={disabled} />
        <FilterSelect label="Severity" value={filters.severity} onChange={(v) => onChange('severity', v)} options={toOptions(SEVERITIES)} disabled={disabled} />
        <FilterSelect label="Review status" value={filters.reviewStatus} onChange={(v) => onChange('reviewStatus', v)} options={toOptions(REVIEW_STATUSES)} disabled={disabled} />
        <FilterSelect label="Verification" value={verifiedValue} onChange={(v) => onChange('isVerified', v)} options={VERIFICATION_OPTIONS} disabled={disabled} />
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-slate-500" aria-live="polite">
          {typeof resultCount === 'number' ? `${resultCount} finding${resultCount === 1 ? '' : 's'}` : ''}
          {hasActiveFilters ? ' match the selected filters' : ''}
        </p>
        {hasActiveFilters && (
          <Button variant="ghost" size="sm" icon={FilterX} onClick={onReset}>
            Clear filters
          </Button>
        )}
      </div>
    </div>
  )
}