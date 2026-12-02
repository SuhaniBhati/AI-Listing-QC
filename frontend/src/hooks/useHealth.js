import { useEffect } from 'react'
import { getHealth } from '../services/api/healthService'
import useAsyncData from './useAsyncData'

/**
 * connection: 'checking' | 'online' | 'degraded' | 'offline'
 * - offline: the request failed (backend unreachable or error response)
 * - degraded: backend answered but status is not "healthy" or database is not "connected"
 */
export default function useHealth({ intervalMs = 30000 } = {}) {
  const { data, loading, error, refresh } = useAsyncData((signal) => getHealth({ signal }), [])

  useEffect(() => {
    if (!intervalMs) return undefined
    const id = setInterval(() => refresh({ silent: true }), intervalMs)
    return () => clearInterval(id)
  }, [intervalMs, refresh])

  let connection = 'checking'
  if (error) connection = 'offline'
  else if (data) connection = data.isHealthy ? 'online' : 'degraded'

  return { health: data, connection, loading: loading && !data, error, refresh }
}