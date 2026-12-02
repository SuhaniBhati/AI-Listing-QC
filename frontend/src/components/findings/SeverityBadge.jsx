import StatusBadge from '../common/StatusBadge'
import { SEVERITIES } from '../../utils/constants'
import { labelFor } from '../../utils/formatters'

const TONES = { critical: 'red', major: 'amber', minor: 'blue' }

export default function SeverityBadge({ severity, size = 'md' }) {
  return (
    <StatusBadge tone={TONES[severity] ?? 'neutral'} dot size={size} title={`Severity: ${labelFor(SEVERITIES, severity)}`}>
      {labelFor(SEVERITIES, severity)}
    </StatusBadge>
  )
}