import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { FileJson, FileText, Play, XCircle } from 'lucide-react'
import Button from '../components/common/Button'
import ErrorState from '../components/common/ErrorState'
import { Spinner } from '../components/common/Loader'
import FileUpload from '../components/listings/FileUpload'
import useListingCheck from '../hooks/useListingCheck'
import { validateJsonObjectFile, validateMarkdownFile } from '../utils/files'
import { getListingKey } from '../utils/identifiers'
import { ROUTES } from '../utils/routes'
import { UPLOAD_RULES } from '../utils/constants'

const CHECKS = [
  'Specification mismatches',
  'Unsupported claims',
  'Prices and discount calculations',
  'Internal inconsistencies',
  'Missing mandatory information',
  'Marketplace policy violations',
]

export default function NewListingQC() {
  const navigate = useNavigate()
  const { runCheck, running, error, cancel } = useListingCheck()
  const [listingFile, setListingFile] = useState(null)
  const [specFile, setSpecFile] = useState(null)
  const [sku, setSku] = useState('')

  const canSubmit = Boolean(listingFile && specFile) && !running

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (!canSubmit) return

    const outcome = await runCheck({ listingFile, specFile, sku })

    if (outcome.ok) {
      const key = getListingKey(outcome.result)
      if (!key) {
        toast.error('The check finished, but the response did not include a listing ID.')
        return
      }
      toast.success(`QC check complete for ${key}.`)
      if (outcome.result.llm_status === 'failed') {
        toast('The AI (LLM) check failed for this listing; only rule-based findings are available.', { duration: 7000 })
      }
      navigate(ROUTES.listingDetails(key))
    } else if (outcome.canceled) {
      toast('Stopped waiting. If the backend already received the files, the listing may still appear in Listing History.', {
        duration: 7000,
      })
    } else if (outcome.error) {
      toast.error(outcome.error.message)
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <form onSubmit={handleSubmit} className="space-y-6 lg:col-span-2" noValidate>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Upload files</h2>
          <p className="mt-1 text-xs text-slate-500">Both files are required. Files are sent to the backend only when you run the check.</p>

          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <FileUpload
              label="Product listing"
              extension={UPLOAD_RULES.listing.extension}
              description="listing.md"
              icon={FileText}
              value={listingFile}
              onChange={setListingFile}
              validate={validateMarkdownFile}
              disabled={running}
            />
            <FileUpload
              label="Specification sheet"
              extension={UPLOAD_RULES.spec.extension}
              description="spec_sheet.json"
              icon={FileJson}
              value={specFile}
              onChange={setSpecFile}
              validate={validateJsonObjectFile}
              disabled={running}
            />
          </div>

          <div className="mt-5 max-w-sm">
            <label htmlFor="sku" className="mb-1 block text-sm font-medium text-slate-700">
              SKU <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <input
              id="sku"
              type="text"
              value={sku}
              onChange={(e) => setSku(e.target.value)}
              disabled={running}
              placeholder="e.g. NVB-X2-BLK"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm text-slate-900 placeholder:text-slate-400 disabled:bg-slate-50"
            />
            <p className="mt-1 text-xs text-slate-500">Sent to the backend as the optional product SKU.</p>
          </div>
        </div>

        {error && <ErrorState error={error} title="The QC check failed" compact />}

        {running && (
          <div role="status" className="flex items-start gap-3 rounded-xl border border-brand-100 bg-brand-50 p-4 text-sm text-brand-700">
            <Spinner className="mt-0.5 h-4 w-4 shrink-0" />
            <p>
              Running the QC check… Rule checks are quick, but the AI check can take a couple of minutes. Keep this page
              open.
            </p>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" size="lg" icon={Play} loading={running} disabled={!canSubmit && !running}>
            Run QC Check
          </Button>
          {running && (
            <Button variant="secondary" size="lg" icon={XCircle} onClick={cancel}>
              Stop waiting
            </Button>
          )}
        </div>
      </form>

      <aside className="h-fit rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900">What gets checked</h2>
        <p className="mt-1 text-xs text-slate-500">
          The listing is compared with the spec sheet, the marketplace content policy and the machine-readable listing rules.
        </p>
        <ul className="mt-4 space-y-2 text-sm text-slate-700">
          {CHECKS.map((check) => (
            <li key={check} className="flex items-start gap-2">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" aria-hidden="true" />
              {check}
            </li>
          ))}
        </ul>
        <p className="mt-4 border-t border-slate-200 pt-4 text-xs text-slate-500">
          Each finding includes evidence, an explanation and a suggested fix. A reviewer then approves or rejects it.
        </p>
      </aside>
    </div>
  )
}