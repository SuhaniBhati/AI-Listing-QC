import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import { ArrowLeft, ExternalLink, FileX, RefreshCw } from 'lucide-react'
import Button from '../components/common/Button'
import EmptyState from '../components/common/EmptyState'
import ErrorState from '../components/common/ErrorState'
import Loader from '../components/common/Loader'
import SeverityBadge from '../components/findings/SeverityBadge'
import CategoryBadge, { DetectedByBadge } from '../components/findings/CategoryBadge'
import ReviewStatusBadge from '../components/findings/ReviewStatusBadge'
import VerificationBadge from '../components/findings/VerificationBadge'
import ConfidenceScore from '../components/findings/ConfidenceScore'
import EvidenceViewer from '../components/findings/EvidenceViewer'
import ReviewActions from '../components/findings/ReviewActions'
import ListingStatusBadge, { LlmStatusBadge } from '../components/listings/ListingStatusBadge'
import ListingMarkdownViewer from '../components/listings/ListingMarkdownViewer'
import SpecSheetViewer from '../components/listings/SpecSheetViewer'
import { useFinding } from '../hooks/useFindings'
import useListingDetails from '../hooks/useListingDetails'
import useReview from '../hooks/useReview'
import { formatDateTime, humanize, labelFor } from '../utils/formatters'
import { REVIEW_DECISIONS } from '../utils/constants'
import { getFindingKey } from '../utils/identifiers'
import { ROUTES } from '../utils/routes'

function Card({ title, children, className = '' }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      {title && <h2 className="mb-3 text-sm font-semibold text-slate-900">{title}</h2>}
      {children}
    </section>
  )
}

export default function FindingDetails() {
  const { findingId } = useParams()
  const { finding, loading, error, notFound, refresh: refreshFinding } = useFinding(findingId)

  const parentKey = finding?.listing_id
  const {
    listing,
    loading: listingLoading,
    error: listingError,
    refresh: refreshListing,
  } = useListingDetails(parentKey)

  const [lastReview, setLastReview] = useState(null)

  const { submitReview, submitting, error: reviewError, clearError } = useReview({
    onSuccess: async (review) => {
      setLastReview(review)
      // The backend recalculates the listing status after a review, so refresh both silently.
      await Promise.all([refreshFinding({ silent: true }), parentKey ? refreshListing({ silent: true }) : null])
    },
  })

  const handleReview = async ({ decision, comment }) => {
    const outcome = await submitReview(getFindingKey(finding), { decision, comment })
    if (outcome.ok) {
      toast.success(`Finding ${labelFor(REVIEW_DECISIONS, decision).toLowerCase()}.`)
    } else if (outcome.error) {
      toast.error(outcome.error.message)
    }
    return outcome
  }

  if (!finding) {
    if (notFound) {
      return (
        <EmptyState
          icon={FileX}
          title="Finding not found"
          description={`No finding with the ID “${findingId}” exists. Its listing may have been deleted.`}
          action={
            <Button as={Link} to={ROUTES.listings} icon={ArrowLeft}>
              Back to Listing History
            </Button>
          }
        />
      )
    }
    if (error) return <ErrorState error={error} title="Could not load this finding" onRetry={refreshFinding} />
    return <Loader label="Loading finding…" block />
  }

  const location = finding.listing_location ?? {}

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button as={Link} to={ROUTES.listingDetails(finding.listing_id)} variant="ghost" size="sm" icon={ArrowLeft}>
          Back to listing {finding.listing_id}
        </Button>
        <Button variant="secondary" size="sm" icon={RefreshCw} loading={loading} onClick={() => refreshFinding()}>
          Refresh
        </Button>
      </div>

      {error && <ErrorState error={error} title="Could not refresh this finding" onRetry={refreshFinding} compact />}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-sm font-semibold text-slate-900">{finding.finding_id}</span>
              <SeverityBadge severity={finding.severity} />
              <CategoryBadge category={finding.category} />
              <DetectedByBadge detectedBy={finding.detected_by} size="md" />
            </div>

            <dl className="mt-5 grid gap-4 sm:grid-cols-2">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Reviewer decision</dt>
                <dd className="mt-1">
                  <ReviewStatusBadge status={finding.review_status} />
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Finding verification</dt>
                <dd className="mt-1">
                  <VerificationBadge verified={finding.is_verified} />
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Confidence</dt>
                <dd className="mt-1">
                  <ConfidenceScore score={finding.confidence_score} />
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Created</dt>
                <dd className="mt-1 text-sm text-slate-900">{formatDateTime(finding.created_at)}</dd>
              </div>
            </dl>

            <div className="mt-5 border-t border-slate-200 pt-5">
              <h3 className="text-xs font-medium uppercase tracking-wide text-slate-500">Explanation</h3>
              <p className="mt-1 text-sm text-slate-900">{finding.explanation || '—'}</p>
            </div>

            <div className="mt-5">
              <h3 className="text-xs font-medium uppercase tracking-wide text-slate-500">Location in listing</h3>
              <p className="mt-1 text-sm text-slate-700">
                Section: <span className="font-medium">{humanize(location.section)}</span>
              </p>
              {location.quote ? (
                <blockquote className="mt-2 break-words rounded-lg border-l-4 border-amber-400 bg-amber-50 px-3 py-2 font-mono text-xs text-slate-900">
                  {location.quote}
                </blockquote>
              ) : (
                <p className="mt-1 text-xs text-slate-500">No specific quote (typically a missing or absent item).</p>
              )}
            </div>

            {finding.suggested_fix && (
              <div className="mt-5 rounded-lg bg-slate-50 px-4 py-3">
                <h3 className="text-xs font-medium uppercase tracking-wide text-slate-500">Suggested fix</h3>
                <p className="mt-1 text-sm text-slate-900">{finding.suggested_fix}</p>
              </div>
            )}
          </Card>

          <EvidenceViewer
            evidence={finding.evidence}
            isVerified={finding.is_verified}
            verificationNotes={finding.verification_notes}
            specSheet={listing?.spec_sheet}
          />
        </div>

        <div className="space-y-6">
          <ReviewActions
            findingId={getFindingKey(finding)}
            reviewStatus={finding.review_status}
            onSubmit={handleReview}
            submitting={submitting}
            error={reviewError}
            onClearError={clearError}
          />

          {lastReview && (
            <Card title="Last decision saved in this session">
              <p className="text-sm text-slate-900">
                <span className="font-medium">{labelFor(REVIEW_DECISIONS, lastReview.decision)}</span> by{' '}
                {lastReview.reviewer || 'reviewer'} · {formatDateTime(lastReview.created_at)}
              </p>
              <p className="mt-2 whitespace-pre-wrap break-words text-sm text-slate-600">
                {lastReview.comment ? lastReview.comment : 'No comment.'}
              </p>
            </Card>
          )}

          <Card title="Parent listing">
            {listingLoading && !listing ? (
              <Loader label="Loading listing…" size="sm" />
            ) : listing ? (
              <div className="space-y-3">
                <p className="break-words text-sm font-medium text-slate-900">{listing.product_name}</p>
                <p className="font-mono text-xs text-slate-500">{listing.listing_id}</p>
                <div className="flex flex-wrap items-center gap-2">
                  <ListingStatusBadge status={listing.qc_status} />
                  {listing.llm_status === 'failed' && <LlmStatusBadge status="failed" size="sm" />}
                </div>
                <Button as={Link} to={ROUTES.listingDetails(listing.listing_id)} variant="secondary" size="sm" icon={ExternalLink}>
                  Open QC report
                </Button>
              </div>
            ) : listingError ? (
              <ErrorState error={listingError} title="Could not load the parent listing" onRetry={refreshListing} compact />
            ) : null}
          </Card>
        </div>
      </div>

      {listing && (
        <div className="grid gap-6 xl:grid-cols-2">
          <ListingMarkdownViewer content={listing.original_content} highlight={finding.listing_location} />
          <SpecSheetViewer
            spec={listing.spec_sheet}
            highlightPath={finding.evidence?.find((e) => e.source === 'spec_sheet' && e.path)?.path}
          />
        </div>
      )}
    </div>
  )
}