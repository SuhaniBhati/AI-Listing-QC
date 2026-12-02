import { useMemo } from 'react'
import { getListing } from '../services/api/listingService'
import { summarizeFindings } from '../utils/findingStats'
import { getListingKey } from '../utils/identifiers'
import useAsyncData from './useAsyncData'

export default function useListingDetails(listingId) {
  const { data, loading, error, refresh } = useAsyncData(
    (signal) => getListing(listingId, { signal }),
    [listingId],
    { enabled: Boolean(listingId) },
  )

  // Ignore data left over from a previous listing while a new one loads.
  const listing = data && getListingKey(data) === listingId ? data : null

  const findings = useMemo(
    () => (Array.isArray(listing?.findings) ? listing.findings : []),
    [listing],
  )
  const summary = useMemo(() => summarizeFindings(findings), [findings])

  return {
    listing,
    findings, // all findings, unfiltered (from GET /api/listings/{id})
    summary,
    loading,
    error,
    notFound: error?.status === 404,
    refresh,
  }
}