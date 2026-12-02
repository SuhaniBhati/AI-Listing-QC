
import { useCallback, useMemo, useState } from 'react'
import { getFinding, getFindingsForListing } from '../services/api/findingService'
import { getFindingKey } from '../utils/identifiers'
import useAsyncData from './useAsyncData'

const EMPTY_FILTERS = { category: '', severity: '', reviewStatus: '', isVerified: '' }

/** Filtered findings for one listing (GET /api/listings/{id}/findings). Only selected filters are sent. */
export default function useFindings(listingId, { enabled = true } = {}) {
  const [filters, setFilters] = useState(EMPTY_FILTERS)

  const { data, loading, error, refresh } = useAsyncData(
    (signal) => getFindingsForListing(listingId, filters, { signal }),
    [listingId, filters.category, filters.severity, filters.reviewStatus, filters.isVerified],
    { enabled: enabled && Boolean(listingId) },
  )

  const setFilter = useCallback((name, value) => {
    setFilters((prev) => {
      let next = value
      if (name === 'isVerified') {
        if (value === 'true' || value === true) next = true
        else if (value === 'false' || value === false) next = false
        else next = ''
      }
      return { ...prev, [name]: next }
    })
  }, [])

  const resetFilters = useCallback(() => setFilters(EMPTY_FILTERS), [])

  const hasActiveFilters = useMemo(
    () => Object.values(filters).some((v) => v !== '' && v !== null && v !== undefined),
    [filters],
  )

  return {
    findings: data ?? [],
    filters,
    setFilter,
    resetFilters,
    hasActiveFilters,
    loading,
    error,
    refresh,
  }
}

/** A single finding (GET /api/findings/{finding_id}). */
export function useFinding(findingId) {
  const { data, loading, error, refresh } = useAsyncData(
    (signal) => getFinding(findingId, { signal }),
    [findingId],
    { enabled: Boolean(findingId) },
  )

  const finding = data && getFindingKey(data) === findingId ? data : null

  return { finding, loading, error, notFound: error?.status === 404, refresh }
}