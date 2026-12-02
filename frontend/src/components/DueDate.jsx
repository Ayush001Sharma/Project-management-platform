import { formatDate, formatDateTime, isOverdue } from '../utils/dates'
import { AlertIcon } from './ui/icons'

/**
 * Due date in local time. Overdue dates (past and not Completed) add an icon and
 * the word "Overdue", so the state never relies on colour alone.
 * @param {string|null} value UTC ISO due date
 * @param {string} status task status
 */
export default function DueDate({ value, status }) {
  if (!value) return <span className="text-gray-500">No due date</span>
  const overdue = isOverdue(value, status)
  return (
    <time
      dateTime={value}
      title={formatDateTime(value)}
      className={overdue ? 'inline-flex items-start gap-1 font-medium text-red-700' : 'whitespace-nowrap'}
    >
      {overdue ? <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" /> : null}
      {overdue ? (
        // Two unbreakable chunks: in a narrow column "· Overdue" moves to its own line
        // instead of the date breaking word by word.
        <span>
          <span className="whitespace-nowrap">{formatDate(value)}</span>{' '}
          <span className="whitespace-nowrap">· Overdue</span>
        </span>
      ) : (
        formatDate(value)
      )}
    </time>
  )
}
