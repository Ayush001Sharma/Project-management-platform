/** Page numbers to show, with '…' gaps, e.g. [1, '…', 4, 5, 6, '…', 10]. */
export function pageItems(page, totalPages) {
  if (totalPages <= 7) return Array.from({ length: totalPages }, (_, i) => i + 1)
  const items = [1]
  const start = Math.max(2, page - 1)
  const end = Math.min(totalPages - 1, page + 1)
  if (start > 2) items.push('…')
  for (let p = start; p <= end; p += 1) items.push(p)
  if (end < totalPages - 1) items.push('…')
  items.push(totalPages)
  return items
}
