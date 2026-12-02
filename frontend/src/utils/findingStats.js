// Counts derived from a findings array. Nothing here is invented: it only counts what the API returned.
export function summarizeFindings(findings = []) {
  const summary = { total: 0, critical: 0, major: 0, minor: 0, byCategory: {} }
  if (!Array.isArray(findings)) return summary

  findings.forEach((finding) => {
    summary.total += 1
    if (finding.severity in summary && finding.severity !== 'total') {
      summary[finding.severity] += 1
    }
    if (finding.category) {
      summary.byCategory[finding.category] = (summary.byCategory[finding.category] || 0) + 1
    }
  })
  return summary
}