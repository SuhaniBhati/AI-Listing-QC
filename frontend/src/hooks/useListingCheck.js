import { useCallback, useEffect, useRef, useState } from 'react'
import { isRequestCanceled } from '../services/api/apiClient'
import { checkListing } from '../services/api/listingService'

/**
 * Runs POST /api/listings/check. A second call while one is running is ignored.
 * Returns { ok, result } | { ok: false, error } | { ok: false, canceled: true }.
 */
export default function useListingCheck() {
  const [running, setRunning] = useState(false)
  const [error, setError] = useState(null)
  const runningRef = useRef(false)
  const controllerRef = useRef(null)

  useEffect(() => () => controllerRef.current?.abort(), [])

  const runCheck = useCallback(async ({ listingFile, specFile, sku }) => {
    if (runningRef.current) return { ok: false, skipped: true }
    runningRef.current = true
    setRunning(true)
    setError(null)

    const controller = new AbortController()
    controllerRef.current = controller

    try {
      const result = await checkListing({ listingFile, specFile, sku, signal: controller.signal })
      return { ok: true, result }
    } catch (err) {
      if (isRequestCanceled(err)) return { ok: false, canceled: true }
      setError(err)
      return { ok: false, error: err }
    } finally {
      runningRef.current = false
      setRunning(false)
    }
  }, [])

  const cancel = useCallback(() => controllerRef.current?.abort(), [])
  const clearError = useCallback(() => setError(null), [])

  return { runCheck, running, error, cancel, clearError }
}