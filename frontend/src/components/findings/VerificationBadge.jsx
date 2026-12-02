import { HelpCircle, ShieldAlert, ShieldCheck } from 'lucide-react'
import StatusBadge from '../common/StatusBadge'

/**
 * verified: true | false | null/undefined.
 * level="finding"  -> the finding's is_verified
 * level="evidence" -> one evidence item's `verified`
 * Unverified is always amber with a warning icon and never worded as "confirmed".
 */
export default function VerificationBadge({ verified, level = 'finding', size = 'md' }) {
  const prefix = level === 'evidence' ? 'Evidence ' : ''
  const cap = (text) => (prefix ? text : text.charAt(0).toUpperCase() + text.slice(1))

  if (verified === true) {
    return (
      <StatusBadge tone="green" icon={ShieldCheck} size={size}>
        {prefix}
        {cap('verified')}
      </StatusBadge>
    )
  }
  if (verified === false) {
    return (
      <StatusBadge tone="amber" icon={ShieldAlert} size={size}>
        {prefix}
        {cap('unverified')}
      </StatusBadge>
    )
  }
  return (
    <StatusBadge tone="neutral" icon={HelpCircle} size={size}>
      {prefix}
      {cap('not checked')}
    </StatusBadge>
  )
}