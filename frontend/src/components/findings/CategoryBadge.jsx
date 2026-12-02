import StatusBadge from '../common/StatusBadge'
import { CATEGORIES } from '../../utils/constants'
import { humanize, labelFor } from '../../utils/formatters'

export default function CategoryBadge({ category, size = 'md' }) {
  return (
    <StatusBadge tone="neutral" size={size} title={`Category: ${labelFor(CATEGORIES, category)}`}>
      {labelFor(CATEGORIES, category)}
    </StatusBadge>
  )
}

const DETECTED_BY = { rule: 'Rule', llm: 'LLM', 'llm+rule': 'LLM + Rule' }

export function DetectedByBadge({ detectedBy, size = 'sm' }) {
  if (!detectedBy) return null
  return (
    <StatusBadge tone="neutral" size={size} title="Detected by">
      {DETECTED_BY[detectedBy] ?? humanize(detectedBy)}
    </StatusBadge>
  )
}