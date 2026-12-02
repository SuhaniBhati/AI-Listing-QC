import axios from 'axios'

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL

if (!rawBaseUrl) {
  console.warn('VITE_API_BASE_URL is not set. Copy .env.example to .env and restart the dev server.')
}

export const API_BASE_URL = (rawBaseUrl || '').replace(/\/+$/, '')

export class ApiError extends Error {
  constructor(message, { status = null, details = null, isNetworkError = false, isTimeout = false } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
    this.isNetworkError = isNetworkError
    this.isTimeout = isTimeout
  }
}

export const isRequestCanceled = (error) => axios.isCancel(error)

// Removes undefined / null / empty-string values so only selected filters are sent.
export function cleanParams(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''),
  )
}

// Handles FastAPI shapes: { detail: "text" } and { detail: [{ loc, msg, type }] }.
function extractMessage(data) {
  if (!data) return null
  if (typeof data === 'string') return data
  const detail = data.detail ?? data.message ?? data.error
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const where = Array.isArray(d?.loc) ? d.loc.filter((p) => p !== 'body').join('.') : ''
        return where ? `${where}: ${d.msg}` : d?.msg
      })
      .filter(Boolean)
      .join('; ')
  }
  if (detail && typeof detail === 'object') return detail.message || JSON.stringify(detail)
  return null
}

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: { Accept: 'application/json' },
  // Content-Type is deliberately NOT set: axios sets JSON for objects, and the browser
  // sets the multipart boundary for FormData.
})

apiClient.interceptors.request.use((config) => {
  if (!API_BASE_URL) {
    return Promise.reject(
      new ApiError('VITE_API_BASE_URL is not configured. Add it to frontend/.env and restart Vite.'),
    )
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (axios.isCancel(error) || error instanceof ApiError) return Promise.reject(error)

    if (error.response) {
      const { status, data } = error.response
      const message = extractMessage(data) || `Request failed with status ${status}.`
      return Promise.reject(new ApiError(message, { status, details: data }))
    }

    if (error.code === 'ECONNABORTED') {
      return Promise.reject(
        new ApiError('The request timed out. The backend may still be processing it.', {
          isTimeout: true,
        }),
      )
    }

    return Promise.reject(
      new ApiError(
        `Cannot reach the backend at ${API_BASE_URL}. Check that the API is running and that CORS allows this origin.`,
        { isNetworkError: true },
      ),
    )
  },
)

export default apiClient