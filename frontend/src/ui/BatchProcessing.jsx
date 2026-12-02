import { useEffect, useMemo, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { Plus, Send } from 'lucide-react'
import Button from '../components/common/Button'
import ErrorState from '../components/common/ErrorState'
import BatchProductForm from '../components/batch/BatchProductForm'
import BatchProgress from '../components/batch/BatchProgress'
import BatchUploader from '../components/batch/BatchUploader'
import useBatchJobs from '../hooks/useBatchJobs'
import { createEmptyProduct, validateProducts } from '../utils/batchValidation'
import { BATCH_LIMITS } from '../utils/constants'

const isBlank = (p) => !p.product_id.trim() && !p.listing_content.trim() && !p.spec_text.trim()

export default function BatchProcessing() {
  const batch = useBatchJobs()
  const [products, setProducts] = useState(() => [createEmptyProduct()])
  const [attempted, setAttempted] = useState(false)
  const notifiedRef = useRef(null)

  const validation = useMemo(() => validateProducts(products), [products])
  const atLimit = products.length >= BATCH_LIMITS.MAX_PRODUCTS
  const tracking = Boolean(batch.batchId)

  // One toast per batch when it finishes.
  useEffect(() => {
    if (!batch.isFinished || !batch.batchId || notifiedRef.current === batch.batchId) return
    notifiedRef.current = batch.batchId
    if (batch.status?.status === 'failed') toast.error('The batch failed.')
    else toast.success('The batch finished processing.')
  }, [batch.isFinished, batch.batchId, batch.status])

  const handleChange = (key, patch) =>
    setProducts((prev) => prev.map((p) => (p.key === key ? { ...p, ...patch } : p)))

  const handleRemove = (key) => setProducts((prev) => (prev.length > 1 ? prev.filter((p) => p.key !== key) : prev))

  const handleAdd = () => {
    if (atLimit) {
      toast.error(`A batch can contain at most ${BATCH_LIMITS.MAX_PRODUCTS} products.`)
      return
    }
    setProducts((prev) => [...prev, createEmptyProduct()])
  }

  const handleFromFiles = (entry) =>
    setProducts((prev) => {
      if (prev.length === 1 && isBlank(prev[0])) return [createEmptyProduct(entry)]
      if (prev.length >= BATCH_LIMITS.MAX_PRODUCTS) return prev
      return [...prev, createEmptyProduct(entry)]
    })

  const handleSubmit = async () => {
    setAttempted(true)
    if (!validation.valid) {
      if (validation.tooMany) toast.error(`A batch can contain at most ${BATCH_LIMITS.MAX_PRODUCTS} products.`)
      else toast.error(`Fix ${Object.keys(validation.errors).length} product(s) with problems before submitting.`)
      return
    }

    const outcome = await batch.submitBatch(validation.payload)
    if (outcome.ok) toast.success(`Batch created with ${outcome.result.total_products ?? validation.count} product(s).`)
    else if (outcome.error) toast.error(outcome.error.message)
  }

  const handleReset = () => {
    batch.reset()
    setProducts([createEmptyProduct()])
    setAttempted(false)
  }

  if (tracking) {
    return (
      <BatchProgress
        batchId={batch.batchId}
        created={batch.created}
        status={batch.status}
        statusError={batch.statusError}
        connection={batch.connection}
        lastEvent={batch.lastEvent}
        isFinished={batch.isFinished}
        onReset={handleReset}
      />
    )
  }

  return (
    <div className="space-y-6">
      <p className="text-sm text-slate-600">
        Check up to {BATCH_LIMITS.MAX_PRODUCTS} products in one background job. Paste each listing and spec sheet, or load
        them from files.
      </p>

      <BatchUploader
        onAdd={handleFromFiles}
        disabled={atLimit || batch.creating}
        disabledReason={atLimit ? `The batch already has ${BATCH_LIMITS.MAX_PRODUCTS} products.` : undefined}
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-slate-900">
          Products{' '}
          <span className="font-normal text-slate-500" aria-live="polite">
            ({products.length} / {BATCH_LIMITS.MAX_PRODUCTS})
          </span>
        </h2>
        <Button variant="secondary" size="sm" icon={Plus} onClick={handleAdd} disabled={atLimit || batch.creating}>
          Add product
        </Button>
      </div>

      <div className="space-y-4">
        {products.map((product, index) => (
          <BatchProductForm
            key={product.key}
            product={product}
            index={index}
            errors={attempted ? (validation.errors[product.key] ?? {}) : {}}
            onChange={handleChange}
            onRemove={handleRemove}
            canRemove={products.length > 1}
            disabled={batch.creating}
            defaultOpen={products.length <= 3 || index === products.length - 1}
          />
        ))}
      </div>

      {batch.createError && <ErrorState error={batch.createError} title="Could not create the batch" compact />}

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
        <Button size="lg" icon={Send} onClick={handleSubmit} loading={batch.creating}>
          Submit batch
        </Button>
        <p className="text-sm text-slate-500">
          {products.length} product{products.length === 1 ? '' : 's'} will be sent as JSON.
        </p>
      </div>
    </div>
  )
}