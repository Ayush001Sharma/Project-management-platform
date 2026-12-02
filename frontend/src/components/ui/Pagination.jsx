import { pageItems } from '../../utils/pagination'
import { ChevronLeftIcon, ChevronRightIcon } from './icons'

// No display utility here: prev/next add `inline-flex`, page numbers add
// `hidden sm:inline-flex`. Mixing `inline-flex` with `hidden` lets one override the other.
const buttonClass =
  'h-10 min-w-10 items-center justify-center rounded-md border px-2 text-sm ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'

/**
 * Pagination matching the backend page shape.
 * @param {number} page current page (1-based)
 * @param {number} totalPages
 * @param {number} total total items
 * @param {number} limit page size
 * @param {(page: number) => void} onPageChange
 */
export default function Pagination({ page, totalPages, total, limit, onPageChange }) {
  if (!total) return null
  const from = Math.min((page - 1) * limit + 1, total)
  const to = Math.min(page * limit, total)

  return (
    <nav
      className="flex flex-col items-center justify-between gap-3 sm:flex-row"
      aria-label="Pagination"
    >
      <p className="text-sm text-gray-600">
        Showing <span className="font-medium">{from}</span>–<span className="font-medium">{to}</span> of{' '}
        <span className="font-medium">{total}</span>
      </p>
      <div className="flex items-center gap-1">
        <button
          type="button"
          className={`${buttonClass} inline-flex border-gray-300 bg-white text-gray-700 hover:bg-gray-50`}
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          aria-label="Previous page"
        >
          <ChevronLeftIcon className="h-4 w-4" />
        </button>
        {pageItems(page, totalPages).map((item, index) =>
          item === '…' ? (
            <span key={`gap-${index}`} className="px-1 text-gray-500" aria-hidden="true">
              …
            </span>
          ) : (
            <button
              key={item}
              type="button"
              onClick={() => onPageChange(item)}
              aria-current={item === page ? 'page' : undefined}
              aria-label={`Page ${item}`}
              className={`${buttonClass} hidden sm:inline-flex ${
                item === page
                  ? 'border-indigo-600 bg-indigo-600 text-white'
                  : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'
              }`}
            >
              {item}
            </button>
          ),
        )}
        <span className="px-2 text-sm text-gray-600 sm:hidden">
          Page {page} of {totalPages}
        </span>
        <button
          type="button"
          className={`${buttonClass} inline-flex border-gray-300 bg-white text-gray-700 hover:bg-gray-50`}
          onClick={() => onPageChange(page + 1)}
          disabled={page >= totalPages}
          aria-label="Next page"
        >
          <ChevronRightIcon className="h-4 w-4" />
        </button>
      </div>
    </nav>
  )
}
