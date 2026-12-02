import ReactMarkdown from 'react-markdown'
import StatusBadge from '../common/StatusBadge'
import VerificationBadge from './VerificationBadge'
import { EVIDENCE_SOURCES } from '../../utils/constants'
import { formatValue, labelFor } from '../../utils/formatters'
import { hasPath } from '../../utils/specPath'

const POLICY_MD = {
  p: (props) => <p className="mb-2 last:mb-0" {...stripNode(props)} />,
  ul: (props) => <ul className="mb-2 list-disc space-y-1 pl-5 last:mb-0" {...stripNode(props)} />,
  li: (props) => <li {...stripNode(props)} />,
  strong: (props) => <strong className="font-semibold text-slate-900" {...stripNode(props)} />,
  code: (props) => <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-xs" {...stripNode(props)} />,
  hr: () => null,
}

function stripNode({ node, ...rest }) {
  return rest
}

// The policy text ends with a Markdown divider ("---"); remove only that trailing divider.
const cleanPolicyText = (text) => String(text).replace(/\n*-{3,}\s*$/, '')

function EvidenceValue({ value }) {
  if (value === null || value === undefined || value === '') return <span className="text-slate-400">—</span>
  if (Array.isArray(value) && value.every((v) => v === null || typeof v !== 'object')) {
    return (
      <ul className="list-disc space-y-0.5 pl-5">
        {value.map((item, index) => (
          <li key={index}>{formatValue(item)}</li>
        ))}
      </ul>
    )
  }
  if (typeof value === 'object') {
    return <pre className="overflow-x-auto rounded bg-slate-100 p-2 font-mono text-xs">{formatValue(value)}</pre>
  }
  return <span className="break-words">{formatValue(value)}</span>
}

const ITEM_STYLES = {
  verified: 'border-emerald-200 bg-white',
  unverified: 'border-dashed border-amber-400 bg-amber-50/60',
  unknown: 'border-slate-200 bg-slate-50',
}

function EvidenceItem({ item, specSheet }) {
  const state = item.verified === true ? 'verified' : item.verified === false ? 'unverified' : 'unknown'
  const pathMissing =
    item.source === 'spec_sheet' && item.path && specSheet && typeof specSheet === 'object' && !hasPath(specSheet, item.path)

  return (
    <li className={`rounded-lg border p-4 ${ITEM_STYLES[state]}`}>
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge tone="neutral" size="sm">
          {labelFor(EVIDENCE_SOURCES, item.source)}
        </StatusBadge>
        {item.policy_id && (
          <StatusBadge tone="violet" size="sm">
            Policy {item.policy_id}
          </StatusBadge>
        )}
        <VerificationBadge verified={item.verified} level="evidence" size="sm" />
      </div>

      {state === 'unverified' && (
        <p className="mt-2 text-xs font-medium text-amber-800">
          This evidence could not be verified. Do not treat it as confirmed.
        </p>
      )}

      {(item.path || (item.value !== null && item.value !== undefined)) && (
        <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-[auto_1fr]">
          {item.path && (
            <>
              <dt className="font-medium text-slate-600">Path</dt>
              <dd className="break-all font-mono text-xs text-slate-900">{item.path}</dd>
            </>
          )}
          {item.value !== null && item.value !== undefined && (
            <>
              <dt className="font-medium text-slate-600">{state === 'unverified' ? 'Cited value (unverified)' : 'Cited value'}</dt>
              <dd className="min-w-0 text-slate-900">
                <EvidenceValue value={item.value} />
              </dd>
            </>
          )}
        </dl>
      )}

      {pathMissing && (
        <p className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          The path <code className="font-mono">{item.path}</code> was not found in this listing&apos;s spec sheet. This is
          a display check only; the verification badge above is the backend&apos;s result.
        </p>
      )}

      {item.policy_text && (
        <div className="mt-3 rounded-md bg-slate-50 px-3 py-2 text-sm text-slate-700">
          <ReactMarkdown components={POLICY_MD}>{cleanPolicyText(item.policy_text)}</ReactMarkdown>
        </div>
      )}
    </li>
  )
}

/**
 * evidence: array from the finding; isVerified / verificationNotes: the finding's own fields.
 * specSheet (optional): used only for the display-only path check.
 */
export default function EvidenceViewer({ evidence, isVerified, verificationNotes, specSheet }) {
  const items = Array.isArray(evidence) ? evidence : []
  const verifiedCount = items.filter((e) => e.verified === true).length

  return (
    <section aria-labelledby="evidence-heading" className="space-y-4">
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center gap-3">
          <h3 id="evidence-heading" className="text-sm font-semibold text-slate-900">
            Finding verification
          </h3>
          <VerificationBadge verified={isVerified} />
        </div>
        <p className="mt-2 text-sm text-slate-700">{verificationNotes ? verificationNotes : 'No verification notes were provided.'}</p>
        <p className="mt-2 text-xs text-slate-500">
          This is the backend&apos;s overall verification of the finding. It is separate from each evidence check below and
          from the reviewer&apos;s approve/reject decision.
        </p>
      </div>

      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-900">
          Evidence{' '}
          <span className="font-normal text-slate-500">
            {items.length > 0 ? `(${verifiedCount} of ${items.length} verified)` : ''}
          </span>
        </h3>
        {items.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-300 px-4 py-6 text-center text-sm text-slate-500">
            This finding has no evidence attached.
          </p>
        ) : (
          <ul className="space-y-3">
            {items.map((item, index) => (
              <EvidenceItem key={`${item.source}-${item.path ?? item.policy_id ?? index}-${index}`} item={item} specSheet={specSheet} />
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}