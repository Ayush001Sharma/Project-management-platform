/*
 * Client-side validation mirroring the backend rules (app/schemas/auth.py).
 * The backend remains the source of truth; these give fast feedback.
 * Each validator returns an error message, or '' when the value is valid.
 */

export const NAME_MAX_LENGTH = 100
export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_BYTES = 72 // bcrypt limit, counted in UTF-8 bytes

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** Length in Unicode code points (what the backend counts), not UTF-16 units. */
const codePointLength = (value) => [...value].length

export function utf8ByteLength(value) {
  return new TextEncoder().encode(value).length
}

export function validateName(name) {
  const trimmed = (name ?? '').trim()
  if (!trimmed) return 'Name is required'
  if (codePointLength(trimmed) > NAME_MAX_LENGTH) return `Name must be at most ${NAME_MAX_LENGTH} characters`
  return ''
}

export function validateEmail(email) {
  const trimmed = (email ?? '').trim()
  if (!trimmed) return 'Email is required'
  if (!EMAIL_PATTERN.test(trimmed)) return 'Enter a valid email address'
  return ''
}

export function validatePassword(password) {
  const value = password ?? ''
  if (!value) return 'Password is required'
  if (codePointLength(value) < PASSWORD_MIN_LENGTH) {
    return `Password must be at least ${PASSWORD_MIN_LENGTH} characters`
  }
  if (utf8ByteLength(value) > PASSWORD_MAX_BYTES) return `Password must be at most ${PASSWORD_MAX_BYTES} bytes`
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) {
    return 'Password must contain at least one letter and one digit'
  }
  return ''
}

function collect(entries) {
  return Object.fromEntries(entries.filter(([, message]) => message))
}

/** @returns {Record<string, string>} errors keyed by field; empty when valid. */
export function validateRegistration({ name, email, password, confirmPassword }) {
  return collect([
    ['name', validateName(name)],
    ['email', validateEmail(email)],
    ['password', validatePassword(password)],
    [
      'confirmPassword',
      !confirmPassword ? 'Please confirm your password' : confirmPassword !== password ? 'Passwords do not match' : '',
    ],
  ])
}

// --- projects (app/schemas/project.py) and tasks (app/schemas/task.py) ---

export const PROJECT_NAME_MAX = 100
export const PROJECT_DESCRIPTION_MAX = 2000
export const TASK_TITLE_MAX = 200
export const TASK_DESCRIPTION_MAX = 5000

function validateRequiredText(value, label, max) {
  const trimmed = (value ?? '').trim()
  if (!trimmed) return `${label} is required`
  if (codePointLength(trimmed) > max) return `${label} must be at most ${max} characters`
  return ''
}

function validateOptionalText(value, label, max) {
  return codePointLength((value ?? '').trim()) > max ? `${label} must be at most ${max} characters` : ''
}

export function validateProject({ name, description }) {
  return collect([
    ['name', validateRequiredText(name, 'Name', PROJECT_NAME_MAX)],
    ['description', validateOptionalText(description, 'Description', PROJECT_DESCRIPTION_MAX)],
  ])
}

export function validateTask({ title, description }) {
  return collect([
    ['title', validateRequiredText(title, 'Title', TASK_TITLE_MAX)],
    ['description', validateOptionalText(description, 'Description', TASK_DESCRIPTION_MAX)],
  ])
}

/** Login only checks presence/format; the server decides whether credentials are right. */
export function validateLogin({ email, password }) {
  return collect([
    ['email', validateEmail(email)],
    ['password', password ? '' : 'Password is required'],
  ])
}
