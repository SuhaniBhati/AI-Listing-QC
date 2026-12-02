import { useId, useMemo, useState } from 'react'
import { CheckCircle2, ChevronDown, Trash2 } from 'lucide-react'

const isPlainObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)

const fieldClass = (invalid) =>
  `w-full rounded-lg border px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 disabled:bg-slate-50 ${
    invalid ? 'border-red-400' : 'border-slate-300'
  }`

/**
 * One batch entry. `errors` (from validateProducts) is shown after a submit attempt;
 * the specification JSON is additionally checked live while typing.
 */
export default function BatchProductForm({
  product,
  index,
  errors = {},
  onChange,
  onRemove,
  canRemove = true,
  disabled = false,
  defaultOpen = true,
}) {
  const uid = useId()
  const [open, setOpen] = useState(defaultOpen)

  const specLive = useMemo(() => {
    if (!product.spec_text.trim()) return null
    try {
      const parsed = JSON.parse(product.spec_text)
      return isPlainObject(parsed)
        ? { ok: true, message: `Valid JSON object (${Object.keys(parsed).length} top-level keys).` }
        : { ok: false, message: 'The specification must be a JSON object ({ … }).' }
    } catch (error) {
      return { ok: false, message: `Invalid JSON: ${error.message}` }
    }
  }, [product.spec_text])

  const specError = specLive?.ok === false ? specLive.message : errors.spec
  const hasErrors = Object.keys(errors).length > 0
  const ids = { id: `${uid}-id`, listing: `${uid}-listing`, spec: `${uid}-spec` }

  return (
    <fieldset className={`rounded-xl border bg-white shadow-sm ${hasErrors ? 'border-red-300' : 'border-slate-200'}`}>
      <legend className="sr-only">Product {index + 1}</legend>

      <div className="flex items-center gap-2 px-4 py-3">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-controls={`${uid}-body`}
          className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 text-left"
        >
          <ChevronDown className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${open ? '' : '-rotate-90'}`} aria-hidden="true" />
          <span className="text-sm font-semibold text-slate-900">Product {index + 1}</span>
          <span className="truncate font-mono text-xs text-slate-500">{product.product_id.trim() || 'No product ID'}</span>
          {hasErrors && <span className="shrink-0 rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700">Needs attention</span>}
        </button>
        <button
          type="button"
          onClick={() => onRemove(product.key)}
          disabled={disabled || !canRemove}
          aria-label={`Remove product ${index + 1}`}
          className="cursor-pointer rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Trash2 className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {open && (
        <div id={`${uid}-body`} className="space-y-4 border-t border-slate-200 px-4 py-4">
          <div>
            <label htmlFor={ids.id} className="mb-1 block text-sm font-medium text-slate-700">
              Product ID
            </label>
            <input
              id={ids.id}
              type="text"
              value={product.product_id}
              onChange={(e) => onChange(product.key, { product_id: e.target.value })}
              disabled={disabled}
              placeholder="e.g. NVB-X2-BLK"
              aria-invalid={errors.product_id ? true : undefined}
              aria-describedby={errors.product_id ? `${ids.id}-err` : undefined}
              className={`${fieldClass(errors.product_id)} font-mono`}
            />
            {errors.product_id && (
              <p id={`${ids.id}-err`} role="alert" className="mt-1 text-xs text-red-600">
                {errors.product_id}
              </p>
            )}
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div>
              <label htmlFor={ids.listing} className="mb-1 block text-sm font-medium text-slate-700">
                Listing content (Markdown)
              </label>
              <textarea
                id={ids.listing}
                value={product.listing_content}
                onChange={(e) => onChange(product.key, { listing_content: e.target.value })}
                disabled={disabled}
                rows={10}
                spellCheck={false}
                placeholder="# Product title&#10;&#10;MRP: …"
                aria-invalid={errors.listing_content ? true : undefined}
                aria-describedby={errors.listing_content ? `${ids.listing}-err` : undefined}
                className={`${fieldClass(errors.listing_content)} font-mono text-xs`}
              />
              {errors.listing_content && (
                <p id={`${ids.listing}-err`} role="alert" className="mt-1 text-xs text-red-600">
                  {errors.listing_content}
                </p>
              )}
            </div>

            <div>
              <label htmlFor={ids.spec} className="mb-1 block text-sm font-medium text-slate-700">
                Specification (JSON)
              </label>
              <textarea
                id={ids.spec}
                value={product.spec_text}
                onChange={(e) => onChange(product.key, { spec_text: e.target.value })}
                disabled={disabled}
                rows={10}
                spellCheck={false}
                placeholder='{ "sku": "…", "mrp_inr": 0 }'
                aria-invalid={specError ? true : undefined}
                aria-describedby={`${ids.spec}-msg`}
                className={`${fieldClass(specError)} font-mono text-xs`}
              />
              <p id={`${ids.spec}-msg`} role={specError ? 'alert' : undefined} className="mt-1 text-xs">
                {specError ? (
                  <span className="text-red-600">{specError}</span>
                ) : specLive?.ok ? (
                  <span className="inline-flex items-center gap-1 text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    {specLive.message}
                  </span>
                ) : null}
              </p>
            </div>
          </div>
        </div>
      )}
    </fieldset>
  )
}