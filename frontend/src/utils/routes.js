export const ROUTES = {
  dashboard: '/',
  newCheck: '/check',
  listings: '/listings',
  listingDetails: (listingId) => `/listings/${encodeURIComponent(listingId)}`,
  findingDetails: (findingId) => `/findings/${encodeURIComponent(findingId)}`,
  batch: '/batch',
}

// Route patterns for <Route path=...> definitions (used by AppRoutes).
export const ROUTE_PATTERNS = {
  dashboard: '/',
  newCheck: '/check',
  listings: '/listings',
  listingDetails: '/listings/:listingId',
  findingDetails: '/findings/:findingId',
  batch: '/batch',
}

function safeDecode(value) {
  try {
    return decodeURIComponent(value)
  } catch {
    return value
  }
}

// Page title + breadcrumbs derived from the URL only (no data fetching).
export function getPageMeta(pathname) {
  const clean = pathname.replace(/\/+$/, '') || '/'
  const root = { label: 'Dashboard', to: ROUTES.dashboard }
  const history = { label: 'Listing History', to: ROUTES.listings }

  if (clean === '/') return { title: 'Dashboard', crumbs: [{ label: 'Dashboard' }] }
  if (clean === '/check') {
    return { title: 'New QC Check', crumbs: [root, { label: 'New QC Check' }] }
  }
  if (clean === '/listings') {
    return { title: 'Listing History', crumbs: [root, { label: 'Listing History' }] }
  }
  if (clean === '/batch') {
    return { title: 'Batch Processing', crumbs: [root, { label: 'Batch Processing' }] }
  }

  let match = clean.match(/^\/listings\/([^/]+)$/)
  if (match) {
    return { title: 'QC Report', crumbs: [root, history, { label: safeDecode(match[1]) }] }
  }

  match = clean.match(/^\/findings\/([^/]+)$/)
  if (match) {
    return { title: 'Finding Details', crumbs: [root, history, { label: safeDecode(match[1]) }] }
  }

  return { title: 'Page not found', crumbs: [root, { label: 'Not found' }] }
}