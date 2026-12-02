import { AlertTriangle, Ban, Bot, CheckCircle2, ClipboardList, Clock, Loader2, XCircle } from 'lucide-react'
import StatusBadge from '../common/StatusBadge'
import { LLM_STATUSES, PROCESSING_STATUSES, QC_STATUSES } from '../../utils/constants'
import { labelFor } from '../../utils/formatters'

// The publishing decision (qc_status) is calculated by the backend. Only red/amber/green mean
// blocked / manual review / ready; processing and LLM status deliberately use other colors.
const QC_STYLES = {
  blocked: { tone: 'red', icon: Ban },
  manual_review: { tone: 'amber', icon: ClipboardList },
  ready_to_publish: { tone: 'green', icon: CheckCircle2 },
  pending: { tone: 'blue', icon: Clock },
}

export default function ListingStatusBadge({ status, size = 'md' }) {
  const style = QC_STYLES[status] ?? { tone: 'neutral', icon: undefined }
  return (
    <StatusBadge tone={style.tone} icon={style.icon} size={size} title={`QC status: ${labelFor(QC_STATUSES, status)}`}>
      {labelFor(QC_STATUSES, status)}
    </StatusBadge>
  )
}

const PROCESSING_STYLES = {
  pending: { tone: 'neutral', icon: Clock },
  processing: { tone: 'blue', icon: Loader2 },
  completed: { tone: 'neutral', icon: CheckCircle2 },
  failed: { tone: 'red', icon: XCircle },
}

export function ProcessingStatusBadge({ status, size = 'md' }) {
  const style = PROCESSING_STYLES[status] ?? { tone: 'neutral', icon: undefined }
  return (
    <StatusBadge tone={style.tone} icon={style.icon} size={size} title={`Processing status: ${labelFor(PROCESSING_STATUSES, status)}`}>
      {labelFor(PROCESSING_STATUSES, status)}
    </StatusBadge>
  )
}

export function LlmStatusBadge({ status, size = 'md' }) {
  const failed = status === 'failed'
  return (
    <StatusBadge
      tone={failed ? 'amber' : 'neutral'}
      icon={failed ? AlertTriangle : Bot}
      size={size}
      title={`LLM status: ${labelFor(LLM_STATUSES, status)}`}
    >
      {failed ? 'LLM check failed' : `LLM ${labelFor(LLM_STATUSES, status)}`}
    </StatusBadge>
  )
}