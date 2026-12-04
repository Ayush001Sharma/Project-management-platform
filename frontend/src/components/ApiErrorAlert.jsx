import { Alert } from './ui'

/**
 * Error alert with an optional list of details, e.g. every unmet condition of a
 * 422 "Task cannot be marked as Completed".
 * @param {string} message
 * @param {string[]} [details]
 */
export default function ApiErrorAlert({ message, details = [] }) {
  return (
    <Alert variant="error" title={message}>
      {details.length > 0 ? (
        <ul className="mt-1 list-disc space-y-0.5 pl-5">
          {details.map((detail) => (
            <li key={detail}>{detail}</li>
          ))}
        </ul>
      ) : null}
    </Alert>
  )
}
