import { BATCH_LIMITS } from './constants'

const isPlainObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)

const makeKey = () =>
  typeof crypto !== 'undefined' && crypto.randomUUID
    ? crypto.randomUUID()
    : `p-${Date.now()}-${Math.random().toString(36).slice(2)}`

// UI state for one batch entry. `spec_text` stays a string while editing and is parsed on validation.
export const createEmptyProduct = (overrides = {}) => ({
  key: makeKey(),
  product_id: '',
  listing_content: '',
  spec_text: '',
  ...overrides,
})

/**
 * Validates the editor state and builds the exact request payload for POST /api/batch/check:
 *   products: [{ listing_content, spec_sheet, product_id }]
 * Returns { valid, errors: { [product.key]: { product_id?, listing_content?, spec? } }, payload, count, tooMany }.
 */
export function validateProducts(products) {
  const errors = {}
  const payload = []
  const seenIds = new Set()
  const tooMany = products.length > BATCH_LIMITS.MAX_PRODUCTS
  let valid = products.length > 0 && !tooMany

  products.forEach((product) => {
    const e = {}
    const id = product.product_id.trim()

    if (!id) e.product_id = 'Product ID is required.'
    else if (seenIds.has(id)) e.product_id = 'Product ID must be unique within the batch.'
    else seenIds.add(id)

    if (!product.listing_content.trim()) e.listing_content = 'Listing content is required.'

    let spec = null
    if (!product.spec_text.trim()) {
      e.spec = 'Specification JSON is required.'
    } else {
      try {
        const parsed = JSON.parse(product.spec_text)
        if (isPlainObject(parsed)) spec = parsed
        else e.spec = 'The specification must be a JSON object ({ … }).'
      } catch (error) {
        e.spec = `Invalid JSON: ${error.message}`
      }
    }

    if (Object.keys(e).length > 0) {
      errors[product.key] = e
      valid = false
    } else {
      payload.push({ product_id: id, listing_content: product.listing_content, spec_sheet: spec })
    }
  })

  return { valid, errors, payload: valid ? payload : null, count: products.length, tooMany }
}