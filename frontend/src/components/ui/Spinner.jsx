/**
 * Spinner.
 * @param {string} [className] size/colour classes (default h-5 w-5)
 * @param {string} [label] accessible label; omit when the spinner is decorative
 */
export default function Spinner({ className = 'h-5 w-5', label }) {
  return (
    <svg
      className={`animate-spin ${className}`}
      viewBox="0 0 24 24"
      fill="none"
      role={label ? 'status' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
    </svg>
  )
}

/** Full-area loading indicator for pages and route guards. */
export function PageLoader({ label = 'Loading…' }) {
  return (
    <div className="flex min-h-[40vh] items-center justify-center text-indigo-600">
      <Spinner className="h-8 w-8" label={label} />
    </div>
  )
}
