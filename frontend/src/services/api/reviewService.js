import apiClient, { ApiError } from './apiClient'
import { DEFAULT_REVIEWER, REVIEW_DECISIONS } from '../../utils/constants'

/** PATCH /api/findings/{finding_id}/review -> ReviewRead */
export async function reviewFinding(findingId, { decision, comment = '', reviewer = DEFAULT_REVIEWER }) {
  if (!Object.keys(REVIEW_DECISIONS).includes(decision)) {
    throw new ApiError('Decision must be "approved" or "rejected".')
  }

  const payload = {
    decision,
    comment: typeof comment === 'string' ? comment.trim() : '',
    reviewer,
  }

  const { data } = await apiClient.patch(
    `/api/findings/${encodeURIComponent(findingId)}/review`,
    payload,
  )
  return data
}