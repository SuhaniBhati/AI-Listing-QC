import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, Clock, Copy, Loader2, XCircle } from 'lucide-react'
import Button from '../common/Button'
import ErrorState from '../common/ErrorState'
import Loader from '../common/Loader'
import StatusBadge from '../common/StatusBadge'
import { BATCH_STATUSES } from '../../utils/constants'
import { formatDateTime, labelFor } from '../../utils/formatters'
import { ROUTES } from '../../utils/routes'

const STATUS_STYLES = {
  pending: { tone: 'neutral', icon: Clock },
  processing: { tone: 'blue', icon: Loader2 },
  completed: { tone: 'green', icon: CheckCircle2 },
  failed: { tone: 'red', icon: XCircle },
}

const CONNECTION_TEXT = {
  connecting: 'Live stream connecting; status is polled every few seconds.',
  live: 'Live stream connected; status is also polled as a fallback.',
  polling: 'Live stream unavailable; polling the status every few seconds.',
  closed: 'Tracking stopped.',
}

function Stat({ label, value, tone = 'text-slate-900' }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className={`mt-1 text-2xl font-semibold ${tone}`}>{value ?? '—'}</dd>
    </div>
  )
}

/** Displays only what the backend returned: the create response and GET /api/batch/{id}. */
export default function BatchProgress({ batchId, created, status, statusError, connection, lastEvent, isFinished, onReset }) {
  const [copied, setCopied] = useState(false)

  const copyId = async () => {
    try {
      await navigator.clipboard.writeText(batchId)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      /* clipboard unavailable: ignore */
    }
  }

  const style = STATUS_STYLES[status?.status ?? created?.status] ?? { tone: 'neutral', icon: undefined }
  const currentStatus = status?.status ?? created?.status
  const percent =
    typeof status?.progress_percent === 'number' ? Math.min(100, Math.max(0, status.progress_percent)) : null
  const total = status?.total_products ?? created?.total_products

  return (
    <section aria-labelledby="batch-progress-heading" className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div className="min-w-0">
          <h2 id="batch-progress-heading" className="text-sm font-semibold text-slate-900">
            Batch progress
          </h2>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            Batch ID
            <code className="break-all rounded bg-slate-100 px-1.5 py-0.5 font-mono text-slate-800">{batchId}</code>
            <button
              type="button"
              onClick={copyId}
              className="inline-flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-slate-500 hover:bg-slate-100"
            >
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              {copied ? 'Copied' : 'Copy'}
            </button>
          </p>
        </div>
        <StatusBadge tone={style.tone} icon={style.icon}>
          {currentStatus ? labelFor(BATCH_STATUSES, currentStatus) : '—'}
        </StatusBadge>
      </div>

      <div className="space-y-5 px-5 py-4">
        {created?.message && <p className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">{created.message}</p>}

        {!status && !statusError ? (
          <Loader label="Waiting for the first status update…" />
        ) : (
          status && (
            <>
              <div>
                <div className="mb-1 flex items-center justify-between text-sm">
                  <span className="font-medium text-slate-700">Progress</span>
                  <span className="text-slate-600">{percent === null ? '—' : `${percent}%`}</span>
                </div>
                <div
                  role="progressbar"
                  aria-label="Batch progress"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={percent ?? undefined}
                  className="h-2.5 overflow-hidden rounded-full bg-slate-200"
                >
                  <div
                    className="h-full rounded-full bg-brand-600 transition-[width] duration-500 motion-reduce:transition-none"
                    style={{ width: `${percent ?? 0}%` }}
                  />
                </div>
              </div>

              <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                <Stat label="Total" value={total} />
                <Stat label="Processed" value={status.processed_products} />
                <Stat label="Successful" value={status.successful_products} tone="text-emerald-700" />
                <Stat label="Failed" value={status.failed_products} tone={status.failed_products > 0 ? 'text-red-700' : 'text-slate-900'} />
              </dl>

              <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
                {[
                  ['Current product', status.current_product],
                  ['Created', formatDateTime(status.created_at)],
                  ['Completed', formatDateTime(status.completed_at)],
                  ['Last updated', formatDateTime(status.updated_at)],
                ].map(([label, value]) => (
                  <div key={label} className="min-w-0">
                    <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
                    <dd className="mt-1 break-words text-slate-900">{value || '—'}</dd>
                  </div>
                ))}
              </dl>

              {isFinished && status.failed_products > 0 && (
                <p className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  {status.failed_products} product(s) failed. The status endpoint reports counts only, not which products failed.
                </p>
              )}
            </>
          )
        )}

        {statusError && <ErrorState error={statusError} title="Could not refresh the batch status" compact />}

        {connection !== 'idle' && CONNECTION_TEXT[connection] && (
          <p className="text-xs text-slate-500" aria-live="polite">
            {CONNECTION_TEXT[connection]}
          </p>
        )}

        {lastEvent && (
          <details className="rounded-lg border border-slate-200 text-xs">
            <summary className="cursor-pointer px-3 py-2 font-medium text-slate-600">Latest live event (raw)</summary>
            <div className="border-t border-slate-200 px-3 py-2">
              <p className="text-slate-500">
                Type: <code className="font-mono">{lastEvent.type}</code> · received {formatDateTime(lastEvent.receivedAt)}
              </p>
              <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-all rounded bg-slate-900 p-2 font-mono text-slate-100">
                {typeof lastEvent.data === 'string' ? lastEvent.data : JSON.stringify(lastEvent.data, null, 2)}
              </pre>
            </div>
          </details>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-5 py-3">
        <Button as={Link} to={ROUTES.listings} variant="secondary" size="sm">
          Open Listing History
        </Button>
        <Button variant="secondary" size="sm" onClick={onReset}>
          {isFinished ? 'Start a new batch' : 'Stop tracking'}
        </Button>
      </div>
    </section>
  )
}