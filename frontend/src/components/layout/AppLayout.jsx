import { useCallback, useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import Sidebar from './Sidebar'
import Header from './Header'
import { getPageMeta } from '../../utils/routes'

/**
 * Shell for every page: sidebar, sticky header, main content and the toast container.
 * Health data arrives as props (App.jsx owns the useHealth hook).
 */
export default function AppLayout({ connection, health, onRefreshHealth }) {
  const { pathname } = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)
  const { title, crumbs } = getPageMeta(pathname)

  const closeMobile = useCallback(() => setMobileOpen(false), [])

  // New page: close the mobile drawer and reset scroll position.
  useEffect(() => {
    setMobileOpen(false)
    window.scrollTo(0, 0)
  }, [pathname])

  useEffect(() => {
    document.title = `${title} · AI Listing QC`
  }, [title])

  return (
    <div className="min-h-full bg-slate-50">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-brand-700 focus:shadow-lg"
      >
        Skip to main content
      </a>

      <Sidebar
        open={mobileOpen}
        onClose={closeMobile}
        connection={connection}
        health={health}
        onRefreshHealth={onRefreshHealth}
      />

      <div className="lg:pl-64">
        <Header
          title={title}
          crumbs={crumbs}
          menuOpen={mobileOpen}
          onMenuClick={() => setMobileOpen(true)}
          connection={connection}
          health={health}
        />
        <main id="main-content" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-6 focus:outline-none sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>

      <Toaster
        position="top-right"
        toastOptions={{
          duration: 4000,
          style: {
            borderRadius: '0.75rem',
            border: '1px solid #e2e8f0',
            color: '#0f172a',
            fontSize: '0.875rem',
          },
        }}
      />
    </div>
  )
}