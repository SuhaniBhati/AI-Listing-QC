import { useMemo, useState } from 'react'
import { AlertTriangle } from 'lucide-react'
import { hasPath } from '../../utils/specPath'

const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)

function Primitive({ value }) {
  if (value === null || value === undefined) return <span className="italic text-slate-400">null</span>
  if (typeof value === 'string') {
    return value === '' ? (
      <span className="italic text-slate-400">(empty string)</span>
    ) : (
      <span className="break-words text-slate-900">{value}</span>
    )
  }
  if (typeof value === 'boolean') {
    return <span className={`font-mono text-xs font-medium ${value ? 'text-emerald-700' : 'text-slate-500'}`}>{String(value)}</span>
  }
  return <span className="font-mono text-xs text-slate-900">{String(value)}</span>
}

function Entry({ name, value, path, highlightPath }) {
  const highlighted = highlightPath && path === highlightPath
  const nested = isObject(value) || Array.isArray(value)
  const empty = nested && (Array.isArray(value) ? value.length === 0 : Object.keys(value).length === 0)

  return (
    <div
      data-spec-path={path}
      className={`rounded-md px-2 py-1.5 ${highlighted ? 'bg-amber-50 ring-1 ring-amber-300' : ''}`}
    >
      <div className={nested && !empty ? '' : 'flex flex-col gap-0.5 sm:flex-row sm:gap-4'}>
        <dt className={`text-sm font-medium text-slate-600 ${nested && !empty ? '' : 'sm:w-48 sm:shrink-0'}`}>
          {name}
        </dt>
        <dd className="min-w-0 flex-1 text-sm">
          {empty ? (
            <span className="italic text-slate-400">{Array.isArray(value) ? '(empty list)' : '(empty object)'}</span>
          ) : nested ? (
            <div className="mt-1 border-l-2 border-slate-200 pl-3">
              <Node value={value} path={path} highlightPath={highlightPath} />
            </div>
          ) : (
            <Primitive value={value} />
          )}
        </dd>
      </div>
    </div>
  )
}

function Node({ value, path, highlightPath }) {
  if (Array.isArray(value)) {
    return (
      <dl className="space-y-0.5">
        {value.map((item, index) => (
          <Entry key={index} name={`[${index}]`} value={item} path={`${path}.${index}`} highlightPath={highlightPath} />
        ))}
      </dl>
    )
  }
  return (
    <dl className="space-y-0.5">
      {Object.entries(value).map(([key, item]) => (
        <Entry key={key} name={key} value={item} path={path ? `${path}.${key}` : key} highlightPath={highlightPath} />
      ))}
    </dl>
  )
}

/**
 * Renders any JSON object (no fixed schema). `highlightPath` (e.g. "battery.capacity_mah")
 * highlights the matching row; if the path is absent from this spec sheet, a note says so.
 */
export default function SpecSheetViewer({ spec, highlightPath }) {
  const [view, setView] = useState('structured')
  const raw = useMemo(() => {
    try {
      return JSON.stringify(spec, null, 2)
    } catch {
      return String(spec)
    }
  }, [spec])

  const valid = isObject(spec) && Object.keys(spec).length > 0
  const pathMissing = Boolean(highlightPath) && valid && !hasPath(spec, highlightPath)

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-900">Product specification</h2>
        <div className="inline-flex rounded-lg border border-slate-200 p-0.5" role="group" aria-label="Specification view">
          {[
            ['structured', 'Structured'],
            ['json', 'JSON'],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setView(key)}
              aria-pressed={view === key}
              className={`cursor-pointer rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                view === key ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="px-5 py-4">
        {pathMissing && (
          <p className="mb-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              The finding cites the path <code className="font-mono">{highlightPath}</code>, but it was not found in
              this spec sheet.
            </span>
          </p>
        )}

        {!valid ? (
          <p className="text-sm text-slate-500">No specification data is available for this listing.</p>
        ) : view === 'json' ? (
          <pre className="max-h-[32rem] overflow-auto rounded-lg bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
            {raw}
          </pre>
        ) : (
          <div className="max-h-[32rem] overflow-auto">
            <Node value={spec} path="" highlightPath={highlightPath} />
          </div>
        )}
      </div>
    </section>
  )
}