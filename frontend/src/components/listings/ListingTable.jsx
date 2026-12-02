import { Link, useNavigate } from 'react-router-dom'
import { Eye, Trash2 } from 'lucide-react'
import Button from '../common/Button'
import { Spinner } from '../common/Loader'
import StatusBadge from '../common/StatusBadge'
import ListingStatusBadge, { LlmStatusBadge } from './ListingStatusBadge'
import { formatDateTime } from '../../utils/formatters'
import { getListingKey } from '../../utils/identifiers'
import { ROUTES } from '../../utils/routes'

// summary: undefined = still loading, null = could not be loaded, object = { total, critical, ... }
function FindingsCount({ summary }) {
  if (summary === undefined) {
    return (
      <span className="inline-flex items-center text-slate-400" role="status">
        <Spinner className="h-3.5 w-3.5" />
        <span className="sr-only">Loading findings count</span>
      </span>
    )
  }
  if (summary === null) {
    return (
      <span className="text-slate-400" title="The findings count could not be loaded">
        —
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-2">
      <span className="font-medium text-slate-900">{summary.total}</span>
      {summary.critical > 0 && (
        <StatusBadge tone="red" size="sm">
          {summary.critical} critical
        </StatusBadge>
      )}
    </span>
  )
}

/**
 * listings: rows from GET /api/listings.
 * findingCounts: { [listing_id]: summary | null | undefined } (useFindingCounts / useDashboardStats).
 * onDelete: optional; when given, each row gets a Delete button.
 */
export default function ListingTable({ listings = [], findingCounts = {}, onDelete }) {
  const navigate = useNavigate()

  const handleRowClick = (event, key) => {
    if (event.target.closest('a, button')) return
    navigate(ROUTES.listingDetails(key))
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <caption className="sr-only">Checked product listings</caption>
        <thead className="bg-slate-50">
          <tr>
            {['Listing ID', 'Product Name', 'SKU', 'Created At', 'Findings', 'QC Status', 'Actions'].map((heading) => (
              <th
                key={heading}
                scope="col"
                className="whitespace-nowrap px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500"
              >
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200 bg-white">
          {listings.map((listing) => {
            const key = getListingKey(listing)
            return (
              <tr
                key={listing.id ?? key}
                onClick={(event) => handleRowClick(event, key)}
                className="cursor-pointer transition-colors hover:bg-slate-50"
              >
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                  <Link to={ROUTES.listingDetails(key)} className="font-medium text-brand-600 hover:underline">
                    {listing.listing_id ?? '—'}
                  </Link>
                </td>
                <td className="max-w-xs px-4 py-3 text-slate-900">
                  <span className="block truncate" title={listing.product_name}>
                    {listing.product_name || '—'}
                  </span>
                </td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-600">{listing.sku || '—'}</td>
                <td className="whitespace-nowrap px-4 py-3 text-slate-600">{formatDateTime(listing.created_at)}</td>
                <td className="whitespace-nowrap px-4 py-3">
                  <FindingsCount summary={findingCounts[key]} />
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <ListingStatusBadge status={listing.qc_status} />
                    {listing.llm_status === 'failed' && <LlmStatusBadge status="failed" size="sm" />}
                  </div>
                </td>
                <td className="whitespace-nowrap px-4 py-3">
                  <div className="flex items-center gap-2">
                    <Button as={Link} to={ROUTES.listingDetails(key)} variant="secondary" size="sm" icon={Eye}>
                      View
                    </Button>
                    {onDelete && (
                      <button
                        type="button"
                        onClick={() => onDelete(listing)}
                        aria-label={`Delete listing ${listing.listing_id}`}
                        className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-transparent px-3 py-1.5 text-sm font-medium text-red-600 transition-colors hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-600"
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                        Delete
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}