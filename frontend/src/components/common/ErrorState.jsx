import { AlertTriangle, RefreshCw } from 'lucide-react'
import Button from './Button'

// Accepts an ApiError (or any Error) from the hooks, or a plain `message`.
export default function ErrorState({
  error,
  title = 'Something went wrong',
  message,
  onRetry,
  retryLabel = 'Try again',
  compact = false,
  className = '',
}) {
  const text = message || error?.message || 'An unexpected error occurred.'
  const status = error?.status

  return (
    <div
      role="alert"
      className={`rounded-xl border border-red-200 bg-red-50 ${compact ? 'p-4' : 'px-6 py-10'} ${className}`}
    >
      <div className={`flex ${compact ? 'items-start gap-3' : 'flex-col items-center text-center'}`}>
        <AlertTriangle
          className={`shrink-0 text-red-500 ${compact ? 'mt-0.5 h-5 w-5' : 'h-8 w-8'}`}
          aria-hidden="true"
        />
        <div className={compact ? 'min-w-0 flex-1' : 'mt-3 max-w-lg'}>
          <h3 className="text-sm font-semibold text-red-800">
            {title}
            {status ? <span className="ml-2 font-normal text-red-600">(HTTP {status})</span> : null}
          </h3>
          <p className="mt-1 break-words text-sm text-red-700">{text}</p>
          {onRetry && (
            <div className={compact ? 'mt-3' : 'mt-4'}>
              <Button variant="secondary" size="sm" icon={RefreshCw} onClick={onRetry}>
                {retryLabel}
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}