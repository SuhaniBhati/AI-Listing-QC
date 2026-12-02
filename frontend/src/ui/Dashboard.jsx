import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { Ban, CheckCircle2, ClipboardList, FilePlus2, FileSearch, Info, ListChecks, RefreshCw } from 'lucide-react'
import Button from '../components/common/Button'
import ErrorState from '../components/common/ErrorState'
import StatCard from '../components/dashboard/StatCard'
import FindingsChart from '../components/dashboard/FindingsChart'
import StatusChart from '../components/dashboard/StatusChart'
import ActivityChart from '../components/dashboard/ActivityChart'
import RecentListings from '../components/dashboard/RecentListings'
import useDashboardStats from '../hooks/useDashboardStats'
import { getListingKey } from '../utils/identifiers'
import { ROUTES } from '../utils/routes'

export default function Dashboard() {
  const {
    loading,
    error,
    refresh,
    totalListings,
    loadedListings,
    truncated,
    statusCounts,
    llmFailedCount,
    recent,
    activity,
    findings,
  } = useDashboardStats()

  // Listings outside the findings lookup window show "—" once counting is done (never a fake 0).
  const recentCounts = useMemo(() => {
    const out = {}
    recent.forEach((listing) => {
      const key = getListingKey(listing)
      out[key] = findings.summaries[key] ?? (findings.loading ? undefined : null)
    })
    return out
  }, [recent, findings.summaries, findings.loading])

  const statsLoading = loading && loadedListings === 0

  if (error && loadedListings === 0) {
    return <ErrorState error={error} title="Could not load the dashboard" onRetry={refresh} />
  }

  const statusHint = truncated ? `Among the ${loadedListings} most recent` : undefined

  let findingsHint
  if (findings.loading) findingsHint = `Counting… ${findings.loaded} of ${findings.of} listings`
  else if (findings.partial) {
    findingsHint = `Counted for ${findings.loaded} of ${totalListings} listings${findings.failed ? ` (${findings.failed} failed)` : ''}`
  }

   const findingsNote =
    statsLoading || findings.loading || loadedListings === 0
      ? undefined
      : findings.partial
        ? `Counted from ${findings.loaded} of ${totalListings} listings (the most recent ones).`
        : `Counted from all ${findings.loaded} listings.`

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">Overview of listing quality checks.</p>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={refresh} loading={loading}>
            Refresh
          </Button>
          <Button as={Link} to={ROUTES.newCheck} size="sm" icon={FilePlus2}>
            New QC Check
          </Button>
        </div>
      </div>

      {error && <ErrorState error={error} title="Could not refresh the dashboard" onRetry={refresh} compact />}

      {truncated && (
        <p role="status" className="flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">
          <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          There are {totalListings} listings, but statistics below use only the {loadedListings} most recent ones. The
          total count is exact.
        </p>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        <StatCard label="Total Listings Checked" value={statsLoading ? null : totalListings} loading={statsLoading} icon={FileSearch} tone="indigo" />
        <StatCard label="Ready to Publish" value={statsLoading ? null : statusCounts.ready_to_publish} loading={statsLoading} icon={CheckCircle2} tone="green" hint={statusHint} />
        <StatCard label="Manual Review Required" value={statsLoading ? null : statusCounts.manual_review} loading={statsLoading} icon={ClipboardList} tone="amber" hint={statusHint} />
        <StatCard label="Blocked Listings" value={statsLoading ? null : statusCounts.blocked} loading={statsLoading} icon={Ban} tone="red" hint={statusHint} />
        <StatCard
          label="Total Findings"
          value={statsLoading || (findings.loading && findings.loaded === 0) ? null : findings.totals.total}
          loading={statsLoading || (findings.loading && findings.loaded === 0)}
          icon={ListChecks}
          tone="slate"
          hint={findingsHint}
        />
      </div>

      {llmFailedCount > 0 && (
        <p className="text-xs text-slate-500">
          {llmFailedCount} of {loadedListings} listings had a failed LLM check, so they only have rule-based findings.
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <FindingsChart byCategory={findings.totals.byCategory} loading={findings.loading} note={findingsNote} />
        <StatusChart counts={statusCounts} loadedListings={loadedListings} truncated={truncated} totalListings={totalListings} />
        <div className="lg:col-span-2">
          <ActivityChart data={activity} loadedListings={loadedListings} truncated={truncated} />
        </div>
      </div>

      <RecentListings listings={recent} findingCounts={recentCounts} loading={loading} onRetry={refresh} />
    </div>
  )
}