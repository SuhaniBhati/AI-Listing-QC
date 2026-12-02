import { Route, Routes } from 'react-router-dom'
import AppLayout from '../components/layout/AppLayout'
import Dashboard from '../ui/Dashboard'
import NewListingQC from '../ui/NewListingQC'
import ListingHistory from '../ui/ListingHistory'
import ListingDetails from '../ui/ListingDetails'
import FindingDetails from '../ui/FindingDetails'
import BatchProcessing from '../ui/BatchProcessing'
import NotFound from '../ui/NotFound'
import { ROUTE_PATTERNS } from '../utils/routes'

export default function AppRoutes({ connection, health, onRefreshHealth }) {
  return (
    <Routes>
      <Route element={<AppLayout connection={connection} health={health} onRefreshHealth={onRefreshHealth} />}>
        <Route path={ROUTE_PATTERNS.dashboard} element={<Dashboard />} />
        <Route path={ROUTE_PATTERNS.newCheck} element={<NewListingQC />} />
        <Route path={ROUTE_PATTERNS.listings} element={<ListingHistory />} />
        <Route path={ROUTE_PATTERNS.listingDetails} element={<ListingDetails />} />
        <Route path={ROUTE_PATTERNS.findingDetails} element={<FindingDetails />} />
        <Route path={ROUTE_PATTERNS.batch} element={<BatchProcessing />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}