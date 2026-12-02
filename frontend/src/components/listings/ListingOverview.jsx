import { AlertTriangle } from 'lucide-react'
import ListingStatusBadge, { LlmStatusBadge, ProcessingStatusBadge } from './ListingStatusBadge'
import { formatDateTime } from '../../utils/formatters'

function Field({ label, children, mono = false }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className={`mt-1 break-words text-sm text-slate-900 ${mono ? 'font-mono text-xs' : ''}`}>{children || '—'}</dd>
    </div>
  )
}

function Tile({ label, value, className }) {
  return (
    <div className={`rounded-lg border px-4 py-3 ${className}`}>
      <p className="text-xs font-medium uppercase tracking-wide opacity-80">{label}</p>
      <p className="mt-1 text-2xl font-semibold">{value}</p>
    </div>
  )
}

/** listing: GET /api/listings/{id} response. summary: { total, critical, major, minor } counted from its findings. */
export default function ListingOverview({ listing, summary }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-200 px-5 py-4">
        <h2 className="break-words text-base font-semibold text-slate-900">{listing.product_name || listing.listing_id}</h2>

        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <div>
            <p className="mb-1 text-xs text-slate-500">QC status (publishing decision)</p>
            <ListingStatusBadge status={listing.qc_status} />
          </div>
          <div>
            <p className="mb-1 text-xs text-slate-500">Processing status</p>
            <ProcessingStatusBadge status={listing.processing_status} />
          </div>
          <div>
            <p className="mb-1 text-xs text-slate-500">LLM status</p>
            <LlmStatusBadge status={listing.llm_status} />
          </div>
        </div>

        {listing.llm_status === 'failed' && (
          <p className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              The AI (LLM) check did not complete for this listing. The findings below come from rule-based checks, so
              issues that need semantic analysis may be missing.
            </span>
          </p>
        )}
      </div>

      <dl className="grid gap-4 px-5 py-4 sm:grid-cols-2 lg:grid-cols-4">
        <Field label="Listing ID" mono>
          {listing.listing_id}
        </Field>
        <Field label="SKU" mono>
          {listing.sku}
        </Field>
        <Field label="Created At">{formatDateTime(listing.created_at)}</Field>
        <Field label="Updated At">{formatDateTime(listing.updated_at)}</Field>
      </dl>

      <div className="grid grid-cols-2 gap-3 border-t border-slate-200 px-5 py-4 lg:grid-cols-4">
        <Tile label="Total findings" value={summary.total} className="border-slate-200 bg-slate-50 text-slate-900" />
        <Tile label="Critical" value={summary.critical} className="border-red-200 bg-red-50 text-red-800" />
        <Tile label="Major" value={summary.major} className="border-amber-200 bg-amber-50 text-amber-800" />
        <Tile label="Minor" value={summary.minor} className="border-blue-200 bg-blue-50 text-blue-800" />
      </div>
    </section>
  )
}