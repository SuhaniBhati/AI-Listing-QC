import { Link } from 'react-router-dom'
import { LayoutDashboard, SearchX } from 'lucide-react'
import Button from '../components/common/Button'
import { ROUTES } from '../utils/routes'

export default function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <span className="rounded-full bg-slate-100 p-4 text-slate-400">
        <SearchX className="h-10 w-10" aria-hidden="true" />
      </span>
      <p className="mt-6 text-sm font-semibold uppercase tracking-wide text-brand-600">404</p>
      <h2 className="mt-2 text-2xl font-semibold text-slate-900">Page not found</h2>
      <p className="mt-2 max-w-md text-sm text-slate-500">
        The page you are looking for doesn’t exist or may have moved.
      </p>
      <div className="mt-6">
        <Button as={Link} to={ROUTES.dashboard} icon={LayoutDashboard}>
          Back to Dashboard
        </Button>
      </div>
    </div>
  )
}