import { UPLOAD_RULES } from './constants'

export function getExtension(name = '') {
  const index = name.lastIndexOf('.')
  return index < 0 ? '' : name.slice(index).toLowerCase()
}

// Reads a File as text and strips a UTF-8 BOM (common in files saved on Windows).
export function readFileAsText(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result ?? '').replace(/^\uFEFF/, ''))
    reader.onerror = () => reject(reader.error || new Error('Could not read the file.'))
    reader.readAsText(file)
  })
}

// Validators return an error string, or null when the file is acceptable.
export async function validateMarkdownFile(file) {
  if (file?.size > UPLOAD_RULES.maxBytes) {
    return `Listing file exceeds maximum size of ${UPLOAD_RULES.maxBytes} bytes.`
  }
  try {
    const text = await readFileAsText(file)
    return text.trim() ? null : 'The file is empty.'
  } catch {
    return 'Could not read the file.'
  }
}

export async function validateJsonObjectFile(file) {
  if (file?.size > UPLOAD_RULES.maxBytes) {
    return `Spec file exceeds maximum size of ${UPLOAD_RULES.maxBytes} bytes.`
  }
  try {
    const text = await readFileAsText(file)
    if (!text.trim()) return 'The file is empty.'
    const parsed = JSON.parse(text)
    if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return 'The spec sheet must be a JSON object ({ … }).'
    }
    return null
  } catch (error) {
    return error instanceof SyntaxError ? `Invalid JSON: ${error.message}` : 'Could not read the file.'
  }
}