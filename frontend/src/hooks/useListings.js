import { useCallback, useEffect, useRef, useState } from 'react'
import { deleteListing, getListings } from '../services/api/listingService'
import { DEFAULT_PAGE_SIZE } from '../utils/constants'
import { getListingKey } from '../utils/identifiers'
import useAsyncData from './useAsyncData'

export default function useListings({ initialPage = 1, initialPerPage = DEFAULT_PAGE_SIZE } = {}) {
  const [page, setPage] = useState(initialPage)
  const [perPage, setPerPageState] = useState(initialPerPage)
  const [deleting, setDeleting] = useState(false)
  const deletingRef = useRef(false)

  const { data, loading, error, refresh } = useAsyncData(
    (signal) => getListings({ page, perPage, signal }),
    [page, perPage],
  )

  const items = data?.items ?? []
  const meta = data?.meta ?? { total: 0, page, per_page: perPage, total_pages: 1 }

  // If the current page no longer exists (e.g. the last item was deleted elsewhere), step back.
  useEffect(() => {
    if (data && page > 1 && page > meta.total_pages) setPage(Math.max(1, meta.total_pages))
  }, [data, page, meta.total_pages])

  const setPerPage = useCallback((value) => {
    setPerPageState(Number(value))
    setPage(1)
  }, [])

  const goToPage = useCallback(
    (next) => setPage(Math.min(Math.max(1, next), Math.max(1, meta.total_pages))),
    [meta.total_pages],
  )

  const removeListing = useCallback(
    async (listing) => {
      if (deletingRef.current) return { ok: false, skipped: true }
      deletingRef.current = true
      setDeleting(true)
      try {
        await deleteListing(getListingKey(listing))
        if (items.length === 1 && page > 1) setPage(page - 1)
        else await refresh({ silent: true })
        return { ok: true }
      } catch (err) {
        return { ok: false, error: err }
      } finally {
        deletingRef.current = false
        setDeleting(false)
      }
    },
    [items.length, page, refresh],
  )

  return {
    items,
    meta,
    page,
    perPage,
    loading,
    error,
    deleting,
    refresh,
    goToPage,
    setPerPage,
    removeListing,
  }
}