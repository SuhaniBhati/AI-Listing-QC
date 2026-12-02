import { Link } from 'react-router-dom'
import { ArrowRight, FilePlus2, FileSearch } from 'lucide-react'
import Button from '../common/Button'
import EmptyState from '../common/EmptyState'
import ErrorState from '../common/ErrorState'
import Loader from '../common/Loader'
import ListingTable from '../listings/ListingTable'
import { ROUTES } from '../../utils/routes'

export default function RecentListings({ listings = [], findingCounts = {}, loading = false, error, onRetry }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Recent listings</h2>
          <p className="mt-0.5 text-xs text-slate-500">Most recently checked</p>
        </div>
        <Link
          to={ROUTES.listings}
          className="inline-flex items-center gap-1 text-sm font-medium text-brand-600 hover:text-brand-700"
        >
          View all
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>

      {loading && listings.length === 0 ? (
        <Loader label="Loading listings…" block />
      ) : error ? (
        <div className="p-5">
          <ErrorState error={error} title="Could not load listings" onRetry={onRetry} compact />
        </div>
      ) : listings.length === 0 ? (
        <div className="p-5">
          <EmptyState
            icon={FileSearch}
            title="No listings checked yet"
            description="Upload a listing and its spec sheet to run your first QC check."
            action={
              <Button as={Link} to={ROUTES.newCheck} icon={FilePlus2}>
                New QC Check
              </Button>
            }
          />
        </div>
      ) : (
        <ListingTable listings={listings} findingCounts={findingCounts} />
      )}
    </section>
  )
}