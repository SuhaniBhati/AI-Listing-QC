import { Loader2 } from 'lucide-react'

export function Spinner({ className = 'h-4 w-4' }) {
  return <Loader2 className={`animate-spin motion-reduce:animate-none ${className}`} aria-hidden="true" />
}

const SIZES = {
  sm: 'h-4 w-4',
  md: 'h-6 w-6',
  lg: 'h-8 w-8',
}

export default function Loader({ label = 'Loading…', size = 'md', block = false, hideLabel = false, className = '' }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center justify-center gap-3 text-slate-500 ${block ? 'py-16' : ''} ${className}`}
    >
      <Spinner className={`${SIZES[size] ?? SIZES.md} text-brand-600`} />
      <span className={hideLabel ? 'sr-only' : 'text-sm'}>{label}</span>
    </div>
  )
}