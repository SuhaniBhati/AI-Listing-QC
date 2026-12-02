import { useCallback, useRef, useState } from 'react'
import { reviewFinding } from '../services/api/reviewService'

/**
 * Submits approve/reject decisions. `onSuccess(review)` runs after a successful PATCH and may
 * be async (use it to refresh the finding and its parent listing). `submitting` stays true
 * until it finishes, and a second submit while one is in flight is ignored.
 */
export default function useReview({ onSuccess } = {}) {
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)
  const inFlightRef = useRef(false)
  const onSuccessRef = useRef(onSuccess)
  onSuccessRef.current = onSuccess

  const submitReview = useCallback(async (findingId, { decision, comment = '' }) => {
    if (inFlightRef.current) return { ok: false, skipped: true }
    inFlightRef.current = true
    setSubmitting(true)
    setError(null)

    let review
    try {
      review = await reviewFinding(findingId, { decision, comment })
    } catch (err) {
      setError(err)
      inFlightRef.current = false
      setSubmitting(false)
      return { ok: false, error: err }
    }

    // The review is saved at this point; a failing refresh must not look like a failed review.
    let refreshError = null
    try {
      await onSuccessRef.current?.(review)
    } catch (err) {
      refreshError = err
    }

    inFlightRef.current = false
    setSubmitting(false)
    return { ok: true, review, refreshError }
  }, [])

  const clearError = useCallback(() => setError(null), [])

  return { submitReview, submitting, error, clearError }
}