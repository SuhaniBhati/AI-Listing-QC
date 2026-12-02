import { useCallback, useEffect, useMemo, useState } from 'react'
import { isRequestCanceled } from '../services/api/apiClient'
import { getAllListings } from '../services/api/listingService'
import { getListingKey } from '../utils/identifiers'
import { runWithConcurrency } from '../utils/concurrency'
import { loadFindingSummary } from './useFindingCounts'

// There is no dashboard endpoint, so statistics are derived from real API data:
//  - listing statuses come from all listing pages (up to 1000 listings),
//  - finding totals come from the newest MAX_FINDING_LOOKUPS listings (one request each).
// The returned coverage fields let the UI state exactly what the numbers represent.
const MAX_FINDING_LOOKUPS = 50
const CONCURRENCY = 4
const ACTIVITY_DAYS = 14

const pad = (n) => String(n).padStart(2, '0')

function dayKey(value) {
  const d = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(d.getTime())) return null
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function buildActivity(items) {
  const perDay = {}
  items.forEach((l) => {
    const key = dayKey(l.created_at)
    if (key) perDay[key] = (perDay[key] || 0) + 1
  })
  const today = new Date()
  const days = []
  for (let i = ACTIVITY_DAYS - 1; i >= 0; i -= 1) {
    const d = new Date(today)
    d.setDate(today.getDate() - i)
    const key = dayKey(d)
    days.push({ date: key, count: perDay[key] || 0 })
  }
  return days
}

export default function useDashboardStats() {
  const [version, setVersion] = useState(0)
  const [listingsState, setListingsState] = useState({
    loading: true,
    error: null,
    items: [],
    total: 0,
    truncated: false,
  })
  const [findingsState, setFindingsState] = useState({
    loading: false,
    summaries: {},
    loaded: 0,
    failed: 0,
    of: 0,
  })

  const refresh = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    const controller = new AbortController()

    async function run() {
      setListingsState((s) => ({ ...s, loading: true, error: null }))
      setFindingsState({ loading: false, summaries: {}, loaded: 0, failed: 0, of: 0 })

      let result
      try {
        result = await getAllListings({ signal: controller.signal })
      } catch (error) {
        if (isRequestCanceled(error)) return
        setListingsState((s) => ({ ...s, loading: false, error }))
        return
      }

      setListingsState({
        loading: false,
        error: null,
        items: result.items,
        total: result.total,
        truncated: result.truncated,
      })

      const targets = result.items.slice(0, MAX_FINDING_LOOKUPS)
      setFindingsState({
        loading: targets.length > 0,
        summaries: {},
        loaded: 0,
        failed: 0,
        of: targets.length,
      })

      await runWithConcurrency(targets, CONCURRENCY, async (listing) => {
        if (controller.signal.aborted) return
        const key = getListingKey(listing)
        try {
          const summary = await loadFindingSummary(listing, controller.signal)
          if (controller.signal.aborted) return
          setFindingsState((prev) => ({
            ...prev,
            summaries: { ...prev.summaries, [key]: summary },
            loaded: prev.loaded + 1,
          }))
        } catch (error) {
          if (isRequestCanceled(error) || controller.signal.aborted) return
          setFindingsState((prev) => ({ ...prev, failed: prev.failed + 1 }))
        }
      })

      if (!controller.signal.aborted) setFindingsState((prev) => ({ ...prev, loading: false }))
    }

    run()
    return () => controller.abort()
  }, [version])

  const { items } = listingsState

  const statusCounts = useMemo(() => {
    const counts = { blocked: 0, manual_review: 0, ready_to_publish: 0, pending: 0, other: 0 }
    items.forEach((l) => {
      if (l.qc_status in counts && l.qc_status !== 'other') counts[l.qc_status] += 1
      else counts.other += 1
    })
    return counts
  }, [items])

  const llmFailedCount = useMemo(() => items.filter((l) => l.llm_status === 'failed').length, [items])

  const recent = useMemo(
    () =>
      [...items]
        .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
        .slice(0, 8),
    [items],
  )

  const activity = useMemo(() => buildActivity(items), [items])

  const findingTotals = useMemo(() => {
    const totals = { total: 0, critical: 0, major: 0, minor: 0, byCategory: {} }
    Object.values(findingsState.summaries).forEach((s) => {
      totals.total += s.total
      totals.critical += s.critical
      totals.major += s.major
      totals.minor += s.minor
      Object.entries(s.byCategory).forEach(([category, n]) => {
        totals.byCategory[category] = (totals.byCategory[category] || 0) + n
      })
    })
    return totals
  }, [findingsState.summaries])

  return {
    loading: listingsState.loading,
    error: listingsState.error,
    refresh,

    totalListings: listingsState.total, // true total from meta.total
    loadedListings: items.length, // how many listings the statistics below are based on
    truncated: listingsState.truncated, // true when more listings exist than were loaded
    statusCounts,
    llmFailedCount,
    recent,
    activity,

    findings: {
      loading: findingsState.loading,
      totals: findingTotals,
      summaries: findingsState.summaries, // { [listing_id]: summary } for table rows
      loaded: findingsState.loaded, // listings whose findings were counted
      failed: findingsState.failed,
      of: findingsState.of,
      // true when findings were counted for fewer listings than exist
      partial: findingsState.of < listingsState.total || findingsState.failed > 0,
    },
  }
}