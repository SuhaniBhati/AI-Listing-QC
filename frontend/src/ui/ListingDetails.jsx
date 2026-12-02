import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, FileX, Info, RefreshCw } from 'lucide-react'
import Button from '../components/common/Button'
import EmptyState from '../components/common/EmptyState'
import ErrorState from '../components/common/ErrorState'
import Loader from '../components/common/Loader'
import ListingOverview from '../components/listings/ListingOverview'
import ListingMarkdownViewer from '../components/listings/ListingMarkdownViewer'
import SpecSheetViewer from '../components/listings/SpecSheetViewer'
import FindingFilters from '../components/findings/FindingFilters'
import FindingTable from '../components/findings/FindingTable'
import useListingDetails from '../hooks/useListingDetails'
import useFindings from '../hooks/useFindings'
import { getFindingKey } from '../utils/identifiers'
import { ROUTES } from '../utils/routes'

export default function ListingDetails() {
  const { listingId } = useParams()
  const { listing, findings: allFindings, summary, loading, error, notFound, refresh } = useListingDetails(listingId)

  // The filtered endpoint is only used once the user selects a filter (no duplicate request otherwise).
  const [filtering, setFiltering] = useState(false)
  const filtered = useFindings(listingId, { enabled: filtering })
  const { resetFilters } = filtered

  const [selected, setSelected] = useState(null)
  const viewerRef = useRef(null)

  useEffect(() => {
    setSelected(null)
    setFiltering(false)
    resetFilters()
  }, [listingId, resetFilters])

  const showFiltered = filtering && filtered.hasActiveFilters
  const visibleFindings = showFiltered ? filtered.findings : allFindings

  const handleFilterChange = useCallback(
    (name, value) => {
      setFiltering(true)
      filtered.setFilter(name, value)
    },
    [filtered],
  )

  const handleResetFilters = () => {
    filtered.resetFilters()
    setFiltering(false)
  }

  const handleRefresh = () => {
    refresh()
    if (showFiltered) filtered.refresh()
  }

  const handleSelect = (finding) => {
    const same = selected && getFindingKey(selected) === getFindingKey(finding)
    setSelected(same ? null : finding)
    if (!same) {
      requestAnimationFrame(() => {
        const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
        viewerRef.current?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' })
      })
    }
  }

  if (!listing) {
    if (notFound) {
      return (
        <EmptyState
          icon={FileX}
          title="Listing not found"
          description={`No listing with the ID “${listingId}” exists. It may have been deleted.`}
          action={
            <Button as={Link} to={ROUTES.listings} icon={ArrowLeft}>
              Back to Listing History
            </Button>
          }
        />
      )
    }
    if (error) return <ErrorState error={error} title="Could not load this listing" onRetry={refresh} />
    return <Loader label="Loading QC report…" block />
  }

  const selectedPath = selected?.evidence?.find((e) => e.source === 'spec_sheet' && e.path)?.path
  const stillProcessing = listing.processing_status && listing.processing_status !== 'completed'

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button as={Link} to={ROUTES.listings} variant="ghost" size="sm" icon={ArrowLeft}>
          Back to history
        </Button>
        <Button variant="secondary" size="sm" icon={RefreshCw} onClick={handleRefresh} loading={loading}>
          Refresh
        </Button>
      </div>

      {error && <ErrorState error={error} title="Could not refresh this listing" onRetry={refresh} compact />}

      {stillProcessing && (
        <p role="status" className="flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">
          <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          This listing is still being processed, so findings may be incomplete. Refresh to see the latest results.
        </p>
      )}

      <ListingOverview listing={listing} summary={summary} />

      <section className="rounded-xl border border-slate-200 bg-white shadow-sm" aria-labelledby="findings-heading">
        <div className="border-b border-slate-200 px-5 py-4">
          <h2 id="findings-heading" className="text-sm font-semibold text-slate-900">
            Findings
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Select a finding’s target icon to highlight its quote in the original listing below.
          </p>
        </div>

        <div className="border-b border-slate-200">
          <FindingFilters
            filters={filtered.filters}
            onChange={handleFilterChange}
            onReset={handleResetFilters}
            hasActiveFilters={filtered.hasActiveFilters}
            resultCount={showFiltered && filtered.loading ? undefined : visibleFindings.length}
          />
        </div>

        {showFiltered && filtered.loading ? (
          <Loader label="Applying filters…" block />
        ) : showFiltered && filtered.error ? (
          <div className="p-5">
            <ErrorState error={filtered.error} title="Could not load filtered findings" onRetry={filtered.refresh} compact />
          </div>
        ) : visibleFindings.length === 0 ? (
          <div className="p-5">
            <EmptyState
              title={showFiltered ? 'No findings match the selected filters' : 'No findings'}
              description={showFiltered ? 'Try clearing a filter.' : 'No findings were reported for this listing.'}
              className="border-0"
            />
          </div>
        ) : (
          <FindingTable
            findings={visibleFindings}
            selectedKey={selected ? getFindingKey(selected) : undefined}
            onSelect={handleSelect}
          />
        )}
      </section>

      <div ref={viewerRef} className="grid scroll-mt-20 gap-6 xl:grid-cols-2">
        <ListingMarkdownViewer
          content={listing.original_content}
          highlight={selected ? selected.listing_location : null}
          onClearHighlight={() => setSelected(null)}
        />
        <SpecSheetViewer spec={listing.spec_sheet} highlightPath={selectedPath} />
      </div>
    </div>
  )
}