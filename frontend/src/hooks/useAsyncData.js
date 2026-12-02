import { useCallback, useEffect, useRef, useState } from 'react'
import { isRequestCanceled } from '../services/api/apiClient'

/**
 * Generic loader used by the other hooks.
 * - fetcher(signal) must return a promise.
 * - Re-fetches when any value in `deps` changes; aborts the previous request.
 * - refresh({ silent: true }) re-fetches without flipping `loading` (no UI flicker) and keeps old data on failure.
 */
export default function useAsyncData(fetcher, deps = [], { enabled = true } = {}) {
  const [state, setState] = useState({ data: null, loading: enabled, error: null })
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher
  const controllerRef = useRef(null)
  const requestIdRef = useRef(0)

  const load = useCallback(async ({ silent = false } = {}) => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    requestIdRef.current += 1
    const requestId = requestIdRef.current

    if (!silent) setState((s) => ({ ...s, loading: true, error: null }))

    try {
      const data = await fetcherRef.current(controller.signal)
      if (requestId !== requestIdRef.current) return undefined
      setState({ data, loading: false, error: null })
      return data
    } catch (error) {
      if (isRequestCanceled(error) || requestId !== requestIdRef.current) return undefined
      setState((s) => ({ ...s, loading: false, error }))
      return undefined
    }
  }, [])

  useEffect(() => {
    if (!enabled) {
      setState({ data: null, loading: false, error: null })
      return undefined
    }
    load()
    return () => controllerRef.current?.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, load, ...deps])

  // While enabled and nothing has loaded yet, report loading even before the effect starts the
  // request. This prevents a one-frame flash of an empty state (e.g. when filters switch on).
  const loading = state.loading || (enabled && state.data === null && state.error === null)
  return { ...state, loading, refresh: load }
}