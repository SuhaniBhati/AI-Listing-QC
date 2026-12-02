import { useId, useState } from 'react'
import { Check, X } from 'lucide-react'
import Button from '../common/Button'
import ConfirmDialog from '../common/ConfirmDialog'
import ErrorState from '../common/ErrorState'
import ReviewStatusBadge from './ReviewStatusBadge'

const COPY = {
  approved: { verb: 'Approve', past: 'approved', variant: 'success', icon: Check },
  rejected: { verb: 'Reject', past: 'rejected', variant: 'danger', icon: X },
}

/**
 * Reviewer controls. The parent supplies onSubmit({ decision, comment }) -> Promise<{ ok }>
 * (it should call useReview().submitReview). The decision is sent only after confirmation, and
 * the dialog cannot be re-submitted or dismissed while the request is running.
 */
export default function ReviewActions({
  findingId,
  reviewStatus,
  onSubmit,
  submitting = false,
  error = null,
  onClearError,
  disabled = false,
}) {
  const commentId = useId()
  const [comment, setComment] = useState('')
  const [pending, setPending] = useState(null) // 'approved' | 'rejected' | null

  const closeDialog = () => {
    if (submitting) return
    setPending(null)
    onClearError?.()
  }

  const handleConfirm = async () => {
    const result = await onSubmit({ decision: pending, comment })
    if (result?.ok) {
      setPending(null)
      setComment('')
    }
    // On failure the dialog stays open and shows the error so the reviewer can retry.
  }

  const copy = pending ? COPY[pending] : null

  return (
    <section aria-labelledby="review-heading" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="review-heading" className="text-sm font-semibold text-slate-900">
          Reviewer decision
        </h2>
        <ReviewStatusBadge status={reviewStatus} />
      </div>

      {reviewStatus && reviewStatus !== 'pending' && (
        <p className="mt-2 text-xs text-slate-500">
          This finding is already {reviewStatus}. Submitting again will send a new decision to the backend.
        </p>
      )}

      <div className="mt-4">
        <label htmlFor={commentId} className="mb-1 block text-sm font-medium text-slate-700">
          Comment <span className="font-normal text-slate-400">(optional)</span>
        </label>
        <textarea
          id={commentId}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          rows={3}
          maxLength={1000}
          disabled={disabled || submitting}
          placeholder="Add context for your decision…"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 disabled:bg-slate-50"
        />
        <p className="mt-1 text-right text-xs text-slate-400">{comment.length}/1000</p>
      </div>

      <div className="mt-2 flex flex-wrap gap-2">
        <Button variant="success" icon={Check} onClick={() => setPending('approved')} disabled={disabled || submitting}>
          Approve finding
        </Button>
        <Button variant="danger" icon={X} onClick={() => setPending('rejected')} disabled={disabled || submitting}>
          Reject finding
        </Button>
      </div>

      <ConfirmDialog
        open={Boolean(pending)}
        onClose={closeDialog}
        onConfirm={handleConfirm}
        loading={submitting}
        title={copy ? `${copy.verb} this finding?` : ''}
        confirmLabel={copy ? `${copy.verb} finding` : 'Confirm'}
        variant={copy?.variant ?? 'primary'}
      >
        <p>
          You are about to mark finding <span className="font-mono text-xs font-medium">{findingId}</span> as{' '}
          <strong>{copy?.past}</strong>.
        </p>
        <p className="mt-3 text-xs font-medium uppercase tracking-wide text-slate-500">Comment</p>
        <p className="mt-1 whitespace-pre-wrap break-words rounded-lg bg-slate-50 px-3 py-2 text-slate-700">
          {comment.trim() || 'No comment'}
        </p>
        {error && <ErrorState error={error} title="Could not save the decision" compact className="mt-4" />}
      </ConfirmDialog>
    </section>
  )
}