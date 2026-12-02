import { useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { FilePlus2, History, Layers, LayoutDashboard, ShieldCheck, X } from 'lucide-react'
import ConnectionStatus from './ConnectionStatus'
import { ROUTES } from '../../utils/routes'

const NAV_ITEMS = [
  {
    label: 'Dashboard',
    to: ROUTES.dashboard,
    icon: LayoutDashboard,
    isActive: (p) => p === '/',
  },
  {
    label: 'New QC Check',
    to: ROUTES.newCheck,
    icon: FilePlus2,
    isActive: (p) => p.startsWith('/check'),
  },
  {
    label: 'Listing History',
    to: ROUTES.listings,
    icon: History,
    // A listing report and its findings belong to the history section.
    isActive: (p) => p.startsWith('/listings') || p.startsWith('/findings'),
  },
  {
    label: 'Batch Processing',
    to: ROUTES.batch,
    icon: Layers,
    isActive: (p) => p.startsWith('/batch'),
  },
]

export default function Sidebar({ open, onClose, connection, health, onRefreshHealth }) {
  const { pathname } = useLocation()

  // Escape closes the mobile drawer.
  useEffect(() => {
    if (!open) return undefined
    const onKeyDown = (e) => e.key === 'Escape' && onClose?.()
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        id="app-sidebar"
        aria-label="Main navigation"
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-[transform,visibility] duration-200 motion-reduce:transition-none lg:visible lg:translate-x-0 ${
          open ? 'visible translate-x-0' : 'invisible -translate-x-full'
        }`}
      >
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-slate-200 px-5">
          <Link to={ROUTES.dashboard} className="flex items-center gap-3" onClick={onClose}>
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-white">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </span>
            <span className="leading-tight">
              <span className="block text-sm font-semibold text-slate-900">AI Listing QC</span>
              <span className="block text-xs text-slate-500">Quality control</span>
            </span>
          </Link>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation"
            className="cursor-pointer rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 lg:hidden"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4">
          <ul className="space-y-1">
            {NAV_ITEMS.map(({ label, to, icon: Icon, isActive }) => {
              const active = isActive(pathname)
              return (
                <li key={to}>
                  <Link
                    to={to}
                    onClick={onClose}
                    aria-current={active ? 'page' : undefined}
                    className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                      active
                        ? 'bg-brand-50 text-brand-700'
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`}
                  >
                    <Icon
                      className={`h-5 w-5 shrink-0 ${active ? 'text-brand-600' : 'text-slate-400'}`}
                      aria-hidden="true"
                    />
                    {label}
                  </Link>
                </li>
              )
            })}
          </ul>
        </nav>

        <div className="shrink-0 border-t border-slate-200 p-3">
          <ConnectionStatus connection={connection} health={health} onRefresh={onRefreshHealth} />
        </div>
      </aside>
    </>
  )
}