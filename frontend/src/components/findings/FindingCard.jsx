import { Link } from 'react-router-dom'
import { Crosshair } from 'lucide-react'
import SeverityBadge from './SeverityBadge'
import CategoryBadge, { DetectedByBadge } from './CategoryBadge'
import ReviewStatusBadge from './ReviewStatusBadge'
import VerificationBadge from './VerificationBadge'
import ConfidenceScore from './ConfidenceScore'
import { humanize } from '../../utils/formatters'
import { getFindingKey } from '../../utils/identifiers'
import { ROUTES } from '../../utils/routes'

// Where in the listing the finding points. Quotes are shown exactly as the API returned them.
export function LocationInfo({ location }) {
    const section = location?.section
    const quote = location?.quote
    if (!section && !quote) return <span className="text-slate-400">—</span>

    return (
        <span className="block break-words text-xs text-slate-500">
            <span className="font-medium text-slate-600">{humanize(section)}</span>
            {quote ? (
                <>
                    {' · '}
                    <q className="line-clamp-2 font-mono text-slate-700">{quote}</q>
                </>
            ) : (
                ' · no specific quote'
            )}
        </span>
    )
}

export default function FindingCard({ finding, selected = false, onSelect }) {
    const key = getFindingKey(finding)

    return (
        <article
            className={`rounded-xl border bg-white p-4 shadow-sm ${selected ? 'border-brand-500 ring-1 ring-brand-500' : 'border-slate-200'
                }`}
        >
            <div className="flex flex-wrap items-center gap-2">
                <Link to={ROUTES.findingDetails(key)} className="font-mono text-xs font-medium text-brand-600 hover:underline">
                    {finding.finding_id}
                </Link>
                <SeverityBadge severity={finding.severity} size="sm" />
                <CategoryBadge category={finding.category} size="sm" />
                <DetectedByBadge detectedBy={finding.detected_by} />
            </div>

            <p className="mt-3 text-sm text-slate-900">{finding.explanation || '—'}</p>
            <div className="mt-2">
                <LocationInfo location={finding.listing_location} />
            </div>

            {finding.suggested_fix && (
                <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700">
                    <span className="font-semibold text-slate-800">Suggested fix: </span>
                    {finding.suggested_fix}
                </p>
            )}

            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
                <ConfidenceScore score={finding.confidence_score} />
                <VerificationBadge verified={finding.is_verified} size="sm" />
                <ReviewStatusBadge status={finding.review_status} size="sm" />
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
                <Link
                    to={ROUTES.findingDetails(key)}
                    className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
                >
                    View details
                </Link>
                {onSelect && (
                    <button
                        type="button"
                        onClick={() => onSelect(finding)}
                        aria-pressed={selected}
                        className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${selected ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-100'
                            }`}
                    >
                        <Crosshair className="h-4 w-4" aria-hidden="true" />
                        {selected ? 'Shown in listing' : 'Show in listing'}
                    </button>
                )}
            </div>
        </article>
    )
}