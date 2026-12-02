export function humanize(value) {
  if (value === null || value === undefined || value === '') return '—'
  return String(value)
    .replace(/[_-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/^\w/, (c) => c.toUpperCase())
}

// Returns the mapped label, or a humanized fallback for values the map doesn't know yet.
export function labelFor(map, value) {
  if (value === null || value === undefined || value === '') return '—'
  return map[value] ?? humanize(value)
}

export function formatDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function formatBytes(bytes) {
  if (typeof bytes !== 'number' || Number.isNaN(bytes)) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

// Confidence is documented as a number (example: 1, README: 0.65–1.00). Show as a percentage.
export function formatConfidence(score) {
  if (typeof score !== 'number' || Number.isNaN(score)) return '—'
  const pct = score <= 1 ? score * 100 : score
  return `${Math.round(pct)}%`
}

// Evidence values can be strings, numbers, booleans, arrays or objects.
export function formatValue(value) {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

export function truncate(text, max = 80) {
  if (!text) return ''
  return text.length > max ? `${text.slice(0, max - 1)}…` : text
}