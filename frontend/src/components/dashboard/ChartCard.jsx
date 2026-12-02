export default function ChartCard({ title, subtitle, children, footer, className = '' }) {
  return (
    <section className={`flex flex-col rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      <div className="border-b border-slate-200 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
        {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
      </div>
      <div className="flex-1 px-5 py-4">{children}</div>
      {footer && <div className="border-t border-slate-200 px-5 py-3 text-xs text-slate-500">{footer}</div>}
    </section>
  )
}