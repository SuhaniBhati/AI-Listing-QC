import apiClient, { ApiError } from './apiClient'
import { DEFAULT_PAGE_SIZE } from '../../utils/constants'

// QC calls an LLM and was observed to take ~2 minutes, so this endpoint gets a longer timeout.
const CHECK_TIMEOUT_MS = 5 * 60 * 1000

const enc = encodeURIComponent

/** POST /api/listings/check (multipart: listing_file, spec_file, optional sku) */
export async function checkListing({ listingFile, specFile, sku, signal }) {
  if (!(listingFile instanceof File)) throw new ApiError('A listing file (.md) is required.')
  if (!(specFile instanceof File)) throw new ApiError('A spec sheet file (.json) is required.')

  const formData = new FormData()
  formData.append('listing_file', listingFile)
  formData.append('spec_file', specFile)
  const trimmedSku = typeof sku === 'string' ? sku.trim() : ''
  if (trimmedSku) formData.append('sku', trimmedSku)

  const { data } = await apiClient.post('/api/listings/check', formData, {
    timeout: CHECK_TIMEOUT_MS,
    signal,
  })
  return data // ListingCheckResponse
}

/** GET /api/listings -> { items, meta: { total, page, per_page, total_pages } } */
export async function getListings({ page = 1, perPage = DEFAULT_PAGE_SIZE, signal } = {}) {
  const { data } = await apiClient.get('/api/listings', {
    params: { page, per_page: perPage },
    signal,
  })
  const items = Array.isArray(data) ? data : (data?.items ?? [])
  const meta = data?.meta ?? {}
  return {
    items,
    meta: {
      total: meta.total ?? items.length,
      page: meta.page ?? page,
      per_page: meta.per_page ?? perPage,
      total_pages: meta.total_pages ?? 1,
    },
  }
}

/**
 * Loads every listing by walking pages of 100 (used for dashboard statistics).
 * `truncated` is true when maxPages stopped the walk before the last page.
 */
export async function getAllListings({ maxPages = 10, signal } = {}) {
  const first = await getListings({ page: 1, perPage: 100, signal })
  const items = [...first.items]
  const totalPages = first.meta.total_pages
  const lastPage = Math.min(totalPages, maxPages)

  for (let page = 2; page <= lastPage; page += 1) {
    const next = await getListings({ page, perPage: 100, signal })
    items.push(...next.items)
  }

  return { items, total: first.meta.total, truncated: totalPages > maxPages }
}

/** GET /api/listings/{listing_id} */
export async function getListing(listingId, { signal } = {}) {
  const { data } = await apiClient.get(`/api/listings/${enc(listingId)}`, { signal })
  return data // ListingDetail
}

/** DELETE /api/listings/{listing_id} -> HTTP 204 */
export async function deleteListing(listingId) {
  await apiClient.delete(`/api/listings/${enc(listingId)}`)
  return true
}