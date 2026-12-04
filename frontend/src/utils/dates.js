/*
 * The API sends UTC ISO-8601 timestamps ("...Z"). These helpers display them in
 * the user's local timezone and convert local input back to UTC.
 * `locale` defaults to the browser's; tests pass one explicitly.
 */

function toDate(value) {
  if (!value) return null
  const date = value instanceof Date ? value : new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

/** "Dec 3, 2026" in local time; '' for empty/invalid input. */
export function formatDate(value, locale) {
  const date = toDate(value)
  return date ? date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' }) : ''
}

/** "Dec 3, 2026, 3:30 PM" in local time; '' for empty/invalid input. */
export function formatDateTime(value, locale) {
  const date = toDate(value)
  return date ? date.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' }) : ''
}

/** A due date is overdue when it is in the past and the task is not Completed. */
export function isOverdue(dueDate, status, now = new Date()) {
  const date = toDate(dueDate)
  return Boolean(date) && status !== 'Completed' && date.getTime() < toDate(now).getTime()
}

/**
 * Convert an <input type="datetime-local"> value ("2026-12-03T15:30", local time)
 * to a UTC ISO string for the API. Returns null for an empty value.
 */
export function localInputToUtcIso(value) {
  const date = toDate(value)
  return date ? date.toISOString() : null
}

/** Convert a UTC ISO string to a datetime-local input value in local time. */
export function utcIsoToLocalInput(value) {
  const date = toDate(value)
  if (!date) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}
