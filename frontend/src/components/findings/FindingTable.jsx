import { Link, useNavigate } from 'react-router-dom'
import { Crosshair } from 'lucide-react'
import FindingCard, { LocationInfo } from './FindingCard'
import SeverityBadge from './SeverityBadge'
import CategoryBadge, { DetectedByBadge } from './CategoryBadge'
import ReviewStatusBadge from './ReviewStatusBadge'
import VerificationBadge from './VerificationBadge'
import ConfidenceScore from './ConfidenceScore'
import { getFindingKey } from '../../utils/identifiers'
import { ROUTES } from '../../utils/routes'

const HEADINGS = ['Finding', 'Category', 'Severity', 'Explanation & location', 'Confidence', 'Verification', 'Review', 'Actions']

/**
 * Table on md+ screens, cards below. Clicking a row (or the ID) opens the finding.
 * `onSelect(finding)` (optional) marks a finding to highlight its quote in the listing viewer.
 */
export default function FindingTable({ findings = [], selectedKey, onSelect }) {
  const navigate = useNavigate()

  const handleRowClick = (event, key) => {
    if (event.target.closest('a, button')) return
    navigate(ROUTES.findingDetails(key))
  }

  return (
    <>
      <div className="hidden overflow-x-auto md:block">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <caption className="sr-only">Findings for this listing</caption>
          <thead className="bg-slate-50">
            <tr>
              {HEADINGS.map((heading) => (
                <th
                  key={heading}
                  scope="col"
                  className="whitespace-nowrap px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500"
                >
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 bg-white">
            {findings.map((finding) => {
              const key = getFindingKey(finding)
              const selected = selectedKey === key
              return (
                <tr
                  key={finding.id ?? key}
                  onClick={(event) => handleRowClick(event, key)}
                  className={`cursor-pointer align-top transition-colors ${selected ? 'bg-brand-50' : 'hover:bg-slate-50'}`}
                >
                  <td className="whitespace-nowrap px-4 py-3">
                    <Link to={ROUTES.findingDetails(key)} className="font-mono text-xs font-medium text-brand-600 hover:underline">
                      {finding.finding_id}
                    </Link>
                    <div className="mt-1">
                      <DetectedByBadge detectedBy={finding.detected_by} />
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <CategoryBadge category={finding.category} />
                  </td>
                  <td className="px-4 py-3">
                    <SeverityBadge severity={finding.severity} />
                  </td>
                  <td className="min-w-[18rem] max-w-md px-4 py-3">
                    <p className="line-clamp-3 text-slate-900" title={finding.explanation}>
                      {finding.explanation || '—'}
                    </p>
                    <div className="mt-1">
                      <LocationInfo location={finding.listing_location} />
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <ConfidenceScore score={finding.confidence_score} />
                  </td>
                  <td className="px-4 py-3">
                    <VerificationBadge verified={finding.is_verified} />
                  </td>
                  <td className="px-4 py-3">
                    <ReviewStatusBadge status={finding.review_status} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <div className="flex items-center gap-1">
                      <Link
                        to={ROUTES.findingDetails(key)}
                        className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
                      >
                        View
                      </Link>
                      {onSelect && (
                        <button
                          type="button"
                          onClick={() => onSelect(finding)}
                          aria-pressed={selected}
                          aria-label={`Show finding ${finding.finding_id} in the listing`}
                          title="Show in listing"
                          className={`cursor-pointer rounded-lg p-2 ${
                            selected ? 'bg-brand-100 text-brand-700' : 'text-slate-500 hover:bg-slate-100'
                          }`}
                        >
                          <Crosshair className="h-4 w-4" aria-hidden="true" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <ul className="space-y-3 p-4 md:hidden">
        {findings.map((finding) => {
          const key = getFindingKey(finding)
          return (
            <li key={finding.id ?? key}>
              <FindingCard finding={finding} selected={selectedKey === key} onSelect={onSelect} />
            </li>
          )
        })}
      </ul>
    </>
  )
}