import { useState } from 'react'
import { Link } from 'react-router-dom'
import toast from 'react-hot-toast'
import { FilePlus2, FileSearch, RefreshCw } from 'lucide-react'
import Button from '../components/common/Button'
import ConfirmDialog from '../components/common/ConfirmDialog'
import EmptyState from '../components/common/EmptyState'
import ErrorState from '../components/common/ErrorState'
import Loader from '../components/common/Loader'
import Pagination from '../components/common/Pagination'
import ListingTable from '../components/listings/ListingTable'
import useListings from '../hooks/useListings'
import useFindingCounts from '../hooks/useFindingCounts'
import { getListingKey } from '../utils/identifiers'
import { ROUTES } from '../utils/routes'

export default function ListingHistory() {
  const { items, meta, page, perPage, loading, error, deleting, refresh, goToPage, setPerPage, removeListing } = useListings()
  const findingCounts = useFindingCounts(items)
  const [toDelete, setToDelete] = useState(null)
  const [deleteError, setDeleteError] = useState(null)

  const closeDelete = () => {
    if (deleting) return
    setToDelete(null)
    setDeleteError(null)
  }

  const handleDelete = async () => {
    if (!toDelete) return
    const key = getListingKey(toDelete)
    const outcome = await removeListing(toDelete)

    if (outcome.ok) {
      toast.success(`Deleted listing ${key}.`)
      setToDelete(null)
      setDeleteError(null)
    } else if (outcome.error) {
      setDeleteError(outcome.error)
      toast.error(`Could not delete ${key}: ${outcome.error.message}`)
    }
  }

  if (loading && items.length === 0 && !error) return <Loader label="Loading listings…" block />
  if (error && items.length === 0) {
    return <ErrorState error={error} title="Could not load listings" onRetry={refresh} />
  }

  if (!loading && meta.total === 0) {
    return (
      <EmptyState
        icon={FileSearch}
        title="No listings checked yet"
        description="Listings appear here after you run a QC check."
        action={
          <Button as={Link} to={ROUTES.newCheck} icon={FilePlus2}>
            New QC Check
          </Button>
        }
      />
    )
  }

  return (
    <div className="space-y-4">
      {error && <ErrorState error={error} title="Could not refresh listings" onRetry={refresh} compact />}

      <section className="rounded-xl border border-slate-200 bg-white shadow-sm" aria-busy={loading}>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">All listings</h2>
            <p className="mt-0.5 text-xs text-slate-500">{meta.total} checked in total, newest first as returned by the backend.</p>
          </div>
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => refresh()} loading={loading}>
            Refresh
          </Button>
        </div>

        <div className={loading ? 'opacity-60 transition-opacity' : ''}>
          <ListingTable listings={items} findingCounts={findingCounts} onDelete={setToDelete} />
        </div>

        <Pagination
          page={page}
          totalPages={meta.total_pages}
          total={meta.total}
          perPage={perPage}
          onPageChange={goToPage}
          onPerPageChange={setPerPage}
          disabled={loading || deleting}
        />
      </section>

      <ConfirmDialog
        open={Boolean(toDelete)}
        onClose={closeDelete}
        onConfirm={handleDelete}
        loading={deleting}
        variant="danger"
        title="Delete this listing?"
        confirmLabel="Delete listing"
      >
        <p>
          <span className="font-mono text-xs font-medium">{toDelete?.listing_id}</span>
          {toDelete?.product_name ? ` – ${toDelete.product_name}` : ''}
        </p>
        <p className="mt-3 text-slate-600">
          This permanently deletes the listing together with all of its findings. This cannot be undone.
        </p>
        {deleteError && <ErrorState error={deleteError} title="Could not delete the listing" compact className="mt-4" />}
      </ConfirmDialog>
    </div>
  )
}