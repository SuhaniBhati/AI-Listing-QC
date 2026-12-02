import apiClient, { API_BASE_URL, ApiError } from './apiClient'
import { BATCH_LIMITS, BATCH_SSE_EVENT_NAMES } from '../../utils/constants'

const enc = encodeURIComponent

const isPlainObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)

/**
 * POST /api/batch/check (JSON body, NOT multipart)
 * products: [{ listing_content: string, spec_sheet: object, product_id: string }]
 */
export async function createBatch(products) {
  if (!Array.isArray(products) || products.length === 0) {
    throw new ApiError('Add at least one product.')
  }
  if (products.length > BATCH_LIMITS.MAX_PRODUCTS) {
    throw new ApiError(`A batch can contain at most ${BATCH_LIMITS.MAX_PRODUCTS} products.`)
  }

  const payload = {
    products: products.map((p, i) => {
      if (typeof p.listing_content !== 'string' || !p.listing_content.trim()) {
        throw new ApiError(`Product ${i + 1}: listing content is required.`)
      }
      if (!isPlainObject(p.spec_sheet)) {
        throw new ApiError(`Product ${i + 1}: spec sheet must be a JSON object.`)
      }
      return {
        listing_content: p.listing_content,
        spec_sheet: p.spec_sheet,
        product_id: p.product_id,
      }
    }),
  }

  const { data } = await apiClient.post('/api/batch/check', payload)
  return data // { batch_id, total_products, status, message }
}

/** GET /api/batch/{batch_id} */
export async function getBatchStatus(batchId, { signal } = {}) {
  const { data } = await apiClient.get(`/api/batch/${enc(batchId)}`, { signal })
  return data
}

/**
 * GET /api/batch/{batch_id}/events (Server-Sent Events)
 *
 * The event format is NOT documented, so this layer does not interpret payloads.
 * It forwards { type, data, raw } to the caller. The hook will use any event only as a
 * trigger to re-fetch GET /api/batch/{batch_id}, which stays the source of truth.
 *
 * Note: EventSource auto-reconnects. Call the returned function to close it once the
 * batch reaches a terminal status.
 */
export function subscribeToBatchEvents(
  batchId,
  { onOpen, onEvent, onError, eventNames = BATCH_SSE_EVENT_NAMES } = {},
) {
  if (typeof EventSource === 'undefined') {
    onError?.({ unsupported: true, closed: true })
    return () => {}
  }

  const source = new EventSource(`${API_BASE_URL}/api/batch/${enc(batchId)}/events`)

  const handle = (event) => {
    let data = event.data
    try {
      data = JSON.parse(event.data)
    } catch {
      /* keep raw string */
    }
    onEvent?.({ type: event.type, data, raw: event.data })
  }

  source.onopen = () => onOpen?.()
  source.onerror = () =>
    onError?.({ unsupported: false, closed: source.readyState === EventSource.CLOSED })
  eventNames.forEach((name) => source.addEventListener(name, handle))

  return () => {
    eventNames.forEach((name) => source.removeEventListener(name, handle))
    source.close()
  }
}