import { Fragment } from 'react'
import { Link } from 'react-router-dom'
import { ChevronRight, Menu } from 'lucide-react'
import ConnectionStatus from './ConnectionStatus'

export default function Header({ title, crumbs = [], onMenuClick, menuOpen, connection, health }) {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex min-h-16 max-w-7xl items-center gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Open navigation"
          aria-controls="app-sidebar"
          aria-expanded={Boolean(menuOpen)}
          className="-ml-1 cursor-pointer rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <div className="min-w-0 flex-1">
          {crumbs.length > 1 && (
            <nav aria-label="Breadcrumb">
              <ol className="flex flex-wrap items-center gap-1 text-xs text-slate-500">
                {crumbs.map((crumb, index) => {
                  const isLast = index === crumbs.length - 1
                  return (
                    <Fragment key={`${crumb.label}-${index}`}>
                      <li className="min-w-0">
                        {isLast || !crumb.to ? (
                          <span
                            aria-current={isLast ? 'page' : undefined}
                            title={crumb.label}
                            className="block max-w-[14rem] truncate font-medium text-slate-700"
                          >
                            {crumb.label}
                          </span>
                        ) : (
                          <Link to={crumb.to} className="hover:text-brand-600 hover:underline">
                            {crumb.label}
                          </Link>
                        )}
                      </li>
                      {!isLast && (
                        <li aria-hidden="true" className="text-slate-300">
                          <ChevronRight className="h-3.5 w-3.5" />
                        </li>
                      )}
                    </Fragment>
                  )
                })}
              </ol>
            </nav>
          )}
          <h1 className="truncate text-lg font-semibold text-slate-900">{title}</h1>
        </div>

        {/* The sidebar shows full status on desktop; this compact copy covers mobile. */}
        <div className="lg:hidden">
          <ConnectionStatus connection={connection} health={health} compact />
        </div>
      </div>
    </header>
  )
}