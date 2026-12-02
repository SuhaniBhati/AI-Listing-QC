// True when a dotted path (e.g. "battery.capacity_mah", "in_the_box.0") exists in `spec`.
export function hasPath(spec, path) {
  if (!path || spec === null || typeof spec !== 'object') return false

  let current = spec
  for (const segment of String(path).split('.')) {
    if (current === null || typeof current !== 'object') return false
    if (Array.isArray(current)) {
      const index = Number(segment)
      if (!Number.isInteger(index) || index < 0 || index >= current.length) return false
      current = current[index]
    } else {
      if (!Object.prototype.hasOwnProperty.call(current, segment)) return false
      current = current[segment]
    }
  }
  return true
}