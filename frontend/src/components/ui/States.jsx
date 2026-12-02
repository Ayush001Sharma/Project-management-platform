import Button from './Button'
import { AlertIcon, InboxIcon } from './icons'

/**
 * Empty state for lists with no data.
 * @param {React.ComponentType} [icon] icon component (default InboxIcon)
 * @param {string} title
 * @param {string} [message]
 * @param {React.ReactNode} [action] e.g. a "Create project" button
 */
export function EmptyState({ icon: IconComponent = InboxIcon, title, message, action }) {
  return (
    <div className="flex flex-col items-center px-4 py-12 text-center">
      <IconComponent className="h-10 w-10 text-gray-400" />
      <h3 className="mt-3 text-base font-semibold text-gray-900">{title}</h3>
      {message ? <p className="mt-1 max-w-sm text-sm text-gray-600">{message}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  )
}

/**
 * Error state with an optional retry.
 * @param {string} [message]
 * @param {() => void} [onRetry] shows a Retry button when given
 */
export function ErrorState({ message = 'Something went wrong.', onRetry }) {
  return (
    <div role="alert" className="flex flex-col items-center px-4 py-12 text-center">
      <AlertIcon className="h-10 w-10 text-red-500" />
      <p className="mt-3 max-w-sm text-sm text-gray-700">{message}</p>
      {onRetry ? (
        <Button variant="secondary" className="mt-4" onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  )
}
