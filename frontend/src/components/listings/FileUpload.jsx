import { useId, useRef, useState } from 'react'
import { AlertCircle, FileText, RefreshCw, Trash2, UploadCloud } from 'lucide-react'
import { formatBytes } from '../../utils/formatters'
import { getExtension } from '../../utils/files'
import { UPLOAD_RULES } from '../../utils/constants'

/**
 * Controlled single-file picker with drag & drop.
 * - value: File | null, onChange(file | null)
 * - extension: required extension, e.g. ".md"
 * - validate(file): optional async check returning an error string or null
 * An invalid file never replaces the current value; the error is shown instead.
 */
export default function FileUpload({
  label,
  description,
  extension,
  value,
  onChange,
  maxBytes = UPLOAD_RULES.maxBytes,
  validate,
  disabled = false,
  icon: Icon = UploadCloud,
}) {
  const inputId = useId()
  const errorId = useId()
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState(null)
  const [checking, setChecking] = useState(false)

  const processFiles = async (fileList) => {
    if (disabled || !fileList || fileList.length === 0) return
    if (fileList.length > 1) {
      setError('Please select a single file.')
      return
    }

    const file = fileList[0]
    const ext = getExtension(file.name)
    if (ext !== extension) {
      setError(`Only ${extension} files are accepted (this file is ${ext ? `"${ext}"` : 'missing an extension'}).`)
      return
    }
    if (file.size === 0) {
      setError('The file is empty.')
      return
    }
    if (file.size > maxBytes) {
      setError(`The file is too large (${formatBytes(file.size)}). The limit is ${formatBytes(maxBytes)}.`)
      return
    }

    if (validate) {
      setChecking(true)
      const message = await validate(file)
      setChecking(false)
      if (message) {
        setError(message)
        return
      }
    }

    setError(null)
    onChange(file)
  }

  const handleInputChange = (event) => {
    const { files } = event.target
    processFiles(files).finally(() => {
      event.target.value = '' // lets the same file be selected again
    })
  }

  const handleRemove = () => {
    setError(null)
    onChange(null)
  }

  const input = (
    <input
      ref={inputRef}
      id={inputId}
      type="file"
      accept={extension}
      className="sr-only"
      onChange={handleInputChange}
      disabled={disabled || checking}
      aria-describedby={error ? errorId : undefined}
      aria-invalid={error ? true : undefined}
    />
  )

  return (
    <div>
      <p className="mb-2 text-sm font-medium text-slate-900">{label}</p>

      {value ? (
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <span className="rounded-lg bg-brand-50 p-2.5 text-brand-600">
            <FileText className="h-5 w-5" aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-slate-900" title={value.name}>
              {value.name}
            </p>
            <p className="text-xs text-slate-500">{formatBytes(value.size)}</p>
          </div>
          {input}
          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              disabled={disabled || checking}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Replace
            </button>
            <button
              type="button"
              onClick={handleRemove}
              disabled={disabled || checking}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-red-600 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Remove
            </button>
          </div>
        </div>
      ) : (
        <label
          htmlFor={inputId}
          onDragEnter={(e) => {
            e.preventDefault()
            if (!disabled) setDragging(true)
          }}
          onDragOver={(e) => e.preventDefault()}
          onDragLeave={(e) => {
            if (!e.currentTarget.contains(e.relatedTarget)) setDragging(false)
          }}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            processFiles(e.dataTransfer.files)
          }}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors focus-within:border-brand-500 focus-within:bg-brand-50 ${
            dragging ? 'border-brand-500 bg-brand-50' : 'border-slate-300 bg-white hover:border-slate-400 hover:bg-slate-50'
          } ${disabled ? 'cursor-not-allowed opacity-60' : ''}`}
        >
          {input}
          <span className="rounded-full bg-slate-100 p-3 text-slate-500">
            <Icon className="h-6 w-6" aria-hidden="true" />
          </span>
          <span className="mt-3 text-sm font-medium text-slate-900">
            {checking ? 'Checking file…' : (
              <>
                Drag & drop, or <span className="text-brand-600 underline">browse</span>
              </>
            )}
          </span>
          {description && <span className="mt-1 text-xs text-slate-500">{description}</span>}
          <span className="mt-1 text-xs text-slate-400">
            {extension} · max {formatBytes(maxBytes)}
          </span>
        </label>
      )}

      {error && (
        <p id={errorId} role="alert" className="mt-2 flex items-start gap-1.5 text-sm text-red-600">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          {error}
        </p>
      )}
    </div>
  )
}