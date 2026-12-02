import { useCallback, useEffect, useRef, useState } from 'react'
import { isRequestCanceled } from '../services/api/apiClient'
import { createBatch, getBatchStatus, subscribeToBatchEvents } from '../services/api/batchService'
import { BATCH_TERMINAL_STATUSES } from '../utils/constants'

const POLL_INTERVAL_MS = 3000

// A batch is finished when the backend says so (status) or has stamped completed_at.
export const isBatchFinished = (status) =>
  Boolean(status) && (BATCH_TERMINAL_STATUSES.includes(status.status) || Boolean(status.completed_at))

/**
 * Creates a batch and tracks it.
 * Source of truth: GET /api/batch/{id}, polled every few seconds while the batch is running.
 * SSE (/events) is opened as an accelerator: any event triggers an immediate re-fetch of the status.
 * Event payloads are not parsed for progress because their format is undocumented; the most
 * recent one is exposed as `lastEvent` so it can be inspected.
 *
 * connection: 'idle' | 'connecting' | 'live' | 'polling' | 'closed'
 */
export default function useBatchJobs() {
  const [batchId, setBatchId] = useState(null)
  const [created, setCreated] = useState(null)
  const [creating, setCreating] = useState(false)
  const [createError, setCreateError] = useState(null)
  const [status, setStatus] = useState(null)
  const [statusError, setStatusError] = useState(null)
  const [connection, setConnection] = useState('idle')
  const [lastEvent, setLastEvent] = useState(null)
  const creatingRef = useRef(false)

  const submitBatch = useCallback(async (products) => {
    if (creatingRef.current) return { ok: false, skipped: true }
    creatingRef.current = true
    setCreating(true)
    setCreateError(null)
    try {
      const result = await createBatch(products)
      setStatus(null)
      setStatusError(null)
      setLastEvent(null)
      setCreated(result)
      setBatchId(result.batch_id)
      return { ok: true, result }
    } catch (err) {
      setCreateError(err)
      return { ok: false, error: err }
    } finally {
      creatingRef.current = false
      setCreating(false)
    }
  }, [])

  // Track an existing batch by ID (e.g. pasted by the user).
  const trackBatch = useCallback((id) => {
    setCreated(null)
    setStatus(null)
    setStatusError(null)
    setLastEvent(null)
    setBatchId(id || null)
  }, [])

  const reset = useCallback(() => {
    setBatchId(null)
    setCreated(null)
    setStatus(null)
    setStatusError(null)
    setCreateError(null)
    setLastEvent(null)
    setConnection('idle')
  }, [])

  useEffect(() => {
    if (!batchId) {
      setConnection('idle')
      return undefined
    }

    let cancelled = false
    let inFlight = false
    let timer = null
    let unsubscribe = null
    const controller = new AbortController()

    const closeStream = () => {
      unsubscribe?.()
      unsubscribe = null
    }

    const poll = async () => {
      if (cancelled || inFlight) return
      inFlight = true
      try {
        const next = await getBatchStatus(batchId, { signal: controller.signal })
        if (cancelled) return
        setStatus(next)
        setStatusError(null)
        if (isBatchFinished(next)) {
          closeStream()
          setConnection('closed')
          return // finished: no further polling
        }
      } catch (err) {
        if (cancelled || isRequestCanceled(err)) return
        setStatusError(err)
        if (err.status === 404) {
          closeStream()
          setConnection('closed')
          return // unknown batch: polling would never succeed
        }
      } finally {
        inFlight = false
      }
      if (!cancelled) timer = setTimeout(poll, POLL_INTERVAL_MS)
    }

    setConnection('connecting')
    unsubscribe = subscribeToBatchEvents(batchId, {
      onOpen: () => !cancelled && setConnection('live'),
      onEvent: (event) => {
        if (cancelled) return
        setLastEvent({ ...event, receivedAt: new Date().toISOString() })
        clearTimeout(timer)
        poll()
      },
      onError: ({ closed }) => {
        if (cancelled) return
        setConnection(closed ? 'polling' : 'connecting')
      },
    })

    poll()

    return () => {
      cancelled = true
      clearTimeout(timer)
      closeStream()
      controller.abort()
    }
  }, [batchId])

  return {
    batchId,
    created, // response of POST /api/batch/check
    creating,
    createError,
    status, // latest GET /api/batch/{id} response
    statusError,
    connection,
    lastEvent,
    isFinished: isBatchFinished(status),
    submitBatch,
    trackBatch,
    reset,
  }
}
