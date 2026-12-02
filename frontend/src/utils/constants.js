export const CATEGORIES = {
  spec_mismatch: 'Spec Mismatch',
  unsupported_claim: 'Unsupported Claim',
  price_numbers: 'Price & Numbers',
  internal_inconsistency: 'Internal Inconsistency',
  missing_info: 'Missing Info',
  policy_violation: 'Policy Violation',
}

export const SEVERITIES = {
  critical: 'Critical',
  major: 'Major',
  minor: 'Minor',
}

export const REVIEW_STATUSES = {
  pending: 'Pending',
  approved: 'Approved',
  rejected: 'Rejected',
}

export const REVIEW_DECISIONS = {
  approved: 'Approved',
  rejected: 'Rejected',
}

export const EVIDENCE_SOURCES = {
  spec_sheet: 'Spec Sheet',
  content_policy: 'Content Policy',
  listing_rules: 'Listing Rules',
  listing: 'Listing',
}

// Publishing status is calculated by the backend; the frontend only displays it.
export const QC_STATUSES = {
  blocked: 'Blocked',
  manual_review: 'Manual Review',
  ready_to_publish: 'Ready to Publish',
  pending: 'Pending',
}

export const PROCESSING_STATUSES = {
  pending: 'Pending',
  processing: 'Processing',
  completed: 'Completed',
  failed: 'Failed',
}

export const LLM_STATUSES = {
  ok: 'OK',
  failed: 'Failed',
}

export const BATCH_STATUSES = {
  pending: 'Pending',
  processing: 'Processing',
  completed: 'Completed',
  failed: 'Failed',
  interrupted: 'Interrupted',
}

// Statuses after which a batch will not change again.
export const BATCH_TERMINAL_STATUSES = ['completed', 'failed', 'interrupted']

export const BATCH_LIMITS = {
  MAX_PRODUCTS: 50,
}

export const PAGE_SIZE_OPTIONS = [10, 20, 50, 100]
export const DEFAULT_PAGE_SIZE = 20

export const DEFAULT_REVIEWER = 'human'

export const UPLOAD_RULES = {
  listing: { extension: '.md,.markdown', label: 'Markdown listing (.md, .markdown)' },
  spec: { extension: '.json', label: 'Spec sheet (.json)' },
  maxBytes: 500_000,
}

// PROVISIONAL: the SSE event names are not documented in the OpenAPI schema.
// "message" (unnamed events) is always handled. Replace/extend once a sample is known.
export const BATCH_SSE_EVENT_NAMES = [
  'message',
  'progress',
  'status',
  'update',
  'complete',
  'completed',
  'error',
  'failed',
]