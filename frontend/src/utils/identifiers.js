// Single place that decides which field is used in URLs and API paths.
// If the backend expects the UUID `id` instead of the business ID, change only these two lines.

export const getListingKey = (listing) => listing?.listing_id ?? listing?.id ?? null

export const getFindingKey = (finding) => finding?.finding_id ?? finding?.id ?? null