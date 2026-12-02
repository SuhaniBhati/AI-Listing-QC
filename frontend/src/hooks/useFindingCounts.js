import { useEffect, useMemo, useState } from 'react'
import { isRequestCanceled } from '../services/api/apiClient'
import { getFindingsForListing } from '../services/api/findingService'
import { getListingKey } from '../utils/identifiers'
import { summarizeFindings } from '../utils/findingStats'
import { runWithConcurrency } from '../utils/concurrency'

const CONCURRENCY = 4

// The list endpoint returns no findings count, so counts are loaded per listing.
// Cached per listing + updated_at so they are not re-fetched on every page change.
const summaryCache = new Map()
const cacheKey = (listing) => `${getListingKey(listing)}::${listing?.updated_at ?? ''}`

export const getCachedFindingSummary = (listing) => summaryCache.get(cacheKey(listing))

export async function loadFindingSummary(listing, signal) {
  const key = cacheKey(listing)
  if (summaryCache.has(key)) return summaryCache.get(key)
  const findings = await getFindingsForListing(getListingKey(listing), {}, { signal })
  const summary = summarizeFindings(findings)
  summaryCache.set(key, summary)
  return summary
}

/**
 * Returns { [listingKey]: summary | null | undefined }
 *   undefined = still loading, null = failed to load, object = { total, critical, major, minor, byCategory }
 */
export default function useFindingCounts(listings) {
  const [counts, setCounts] = useState({})

  const signature = useMemo(
    () =>
      (Array.isArray(listings) ? listings : [])
        .map((l) => cacheKey(l))
        .join('|'),
    [listings],
  )

  useEffect(() => {
    const items = Array.isArray(listings) ? listings : []
    const initial = {}
    const pending = []

    items.forEach((listing) => {
      const key = getListingKey(listing)
      if (!key) return
      const cached = getCachedFindingSummary(listing)
      if (cached) initial[key] = cached
      else pending.push(listing)
    })

    setCounts(initial)
    if (pending.length === 0) return undefined

    const controller = new AbortController()

    runWithConcurrency(pending, CONCURRENCY, async (listing) => {
      if (controller.signal.aborted) return
      const key = getListingKey(listing)
      try {
        const summary = await loadFindingSummary(listing, controller.signal)
        if (!controller.signal.aborted) setCounts((prev) => ({ ...prev, [key]: summary }))
      } catch (error) {
        if (isRequestCanceled(error) || controller.signal.aborted) return
        setCounts((prev) => ({ ...prev, [key]: null }))
      }
    })

    return () => controller.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature])

  return counts
}