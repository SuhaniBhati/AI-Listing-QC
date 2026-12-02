import { useState } from 'react'
import { FileJson, FileText, Plus } from 'lucide-react'
import Button from '../common/Button'
import FileUpload from '../listings/FileUpload'
import { readFileAsText, validateJsonObjectFile, validateMarkdownFile } from '../../utils/files'
import { UPLOAD_RULES } from '../../utils/constants'

const stripExtension = (name) => name.replace(/\.[^.]+$/, '')

/**
 * Reads one .md + one .json file in the browser and hands the contents to the parent as a
 * batch entry (onAdd). Nothing is uploaded here: the batch endpoint takes JSON, not files.
 * The product ID defaults to the spec's `sku` (or the listing's file name) and stays editable.
 */
export default function BatchUploader({ onAdd, disabled = false, disabledReason }) {
  const [listingFile, setListingFile] = useState(null)
  const [specFile, setSpecFile] = useState(null)
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState(null)

  const handleAdd = async () => {
    if (!listingFile || !specFile || adding) return
    setAdding(true)
    setError(null)
    try {
      const [listingContent, specText] = await Promise.all([readFileAsText(listingFile), readFileAsText(specFile)])
      const spec = JSON.parse(specText)
      const sku = typeof spec?.sku === 'string' ? spec.sku.trim() : ''

      onAdd({
        product_id: sku || stripExtension(listingFile.name),
        listing_content: listingContent,
        spec_text: specText,
      })
      setListingFile(null)
      setSpecFile(null)
    } catch (err) {
      setError(err instanceof SyntaxError ? `The spec file is not valid JSON: ${err.message}` : 'Could not read one of the files.')
    } finally {
      setAdding(false)
    }
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h3 className="text-sm font-semibold text-slate-900">Add a product from files</h3>
      <p className="mt-1 text-xs text-slate-500">
        Select a listing and its spec sheet. They are read in your browser and added to the batch below.
      </p>

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <FileUpload
          label="Listing (Markdown)"
          extension={UPLOAD_RULES.listing.extension}
          description="listing.md"
          icon={FileText}
          value={listingFile}
          onChange={setListingFile}
          validate={validateMarkdownFile}
          disabled={disabled || adding}
        />
        <FileUpload
          label="Spec sheet (JSON)"
          extension={UPLOAD_RULES.spec.extension}
          description="spec_sheet.json"
          icon={FileJson}
          value={specFile}
          onChange={setSpecFile}
          validate={validateJsonObjectFile}
          disabled={disabled || adding}
        />
      </div>

      {error && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {error}
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button icon={Plus} onClick={handleAdd} loading={adding} disabled={disabled || !listingFile || !specFile}>
          Add product to batch
        </Button>
        {disabled && disabledReason && <p className="text-xs text-slate-500">{disabledReason}</p>}
      </div>
    </div>
  )
}