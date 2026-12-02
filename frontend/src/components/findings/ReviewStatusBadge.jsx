import { CheckCircle2, Clock, XCircle } from 'lucide-react'
import StatusBadge from '../common/StatusBadge'
import { REVIEW_STATUSES } from '../../utils/constants'
import { labelFor } from '../../utils/formatters'

// review_status = the human reviewer's decision. It is NOT verification (see VerificationBadge).
const STYLES = {
    pending: { tone: 'neutral', icon: Clock },
    approved: { tone: 'green', icon: CheckCircle2 },
    rejected: { tone: 'violet', icon: XCircle },
}

export default function ReviewStatusBadge({ status, size = 'md' }) {
    const style = STYLES[status] ?? { tone: 'neutral', icon: undefined }
    return (
        <StatusBadge tone={style.tone} icon={style.icon} size={size} title={`Review status: ${labelFor(REVIEW_STATUSES, status)}`}>
            Review: {labelFor(REVIEW_STATUSES, status)}
        </StatusBadge>
    )
}