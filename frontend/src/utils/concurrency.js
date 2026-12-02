// Runs `worker` over `items` with at most `limit` running at once.
// The worker must handle its own errors (it should not throw).
export async function runWithConcurrency(items, limit, worker) {
  let next = 0
  const runners = Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (next < items.length) {
      const current = next
      next += 1
      await worker(items[current], current)
    }
  })
  await Promise.all(runners)
}