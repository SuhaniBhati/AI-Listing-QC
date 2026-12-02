import apiClient, { cleanParams } from './apiClient'

const enc = encodeURIComponent

/** GET /api/findings/{finding_id} */
export async function getFinding(findingId, { signal } = {}) {
  const { data } = await apiClient.get(`/api/findings/${enc(findingId)}`, { signal })
  return data
}

/**
 * GET /api/listings/{listing_id}/findings
 * Only filters that were actually selected are sent. `isVerified` is tri-state:
 * true / false / null (null or '' = no filter).
 */
export async function getFindingsForListing(listingId, filters = {}, { signal } = {}) {
  const { category, severity, reviewStatus, isVerified } = filters
  const { data } = await apiClient.get(`/api/listings/${enc(listingId)}/findings`, {
    params: cleanParams({
      category,
      severity,
      review_status: reviewStatus,
      is_verified: typeof isVerified === 'boolean' ? isVerified : undefined,
    }),
    signal,
  })
  return Array.isArray(data) ? data : []
}