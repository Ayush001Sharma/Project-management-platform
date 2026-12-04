import { useId, useState } from 'react'

import { EyeIcon, EyeOffIcon } from './icons'

const controlBase =
  'block min-h-10 w-full rounded-md border bg-white px-3 py-2 text-sm text-gray-900 placeholder:text-gray-500 ' +
  'focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ' +
  'disabled:bg-gray-100 disabled:text-gray-500'

function controlClass(error, extra = '') {
  return `${controlBase} ${error ? 'border-red-500' : 'border-gray-300'} ${extra}`
}

/**
 * Shared label / hint / error wrapper. Wires aria-invalid and aria-describedby
 * onto the control through the render prop.
 * @param {string} label visible label (required for accessibility)
 * @param {string} [hint] helper text under the field
 * @param {string} [error] error text; marks the control invalid
 * @param {boolean} [required] adds a visual marker (the control gets `required` from props)
 */
function Field({ id, label, hint, error, required, children }) {
  const generatedId = useId()
  const controlId = id || generatedId
  const hintId = hint ? `${controlId}-hint` : undefined
  const errorId = error ? `${controlId}-error` : undefined
  const describedBy = [hintId, errorId].filter(Boolean).join(' ') || undefined

  return (
    <div className="space-y-1">
      <label htmlFor={controlId} className="block text-sm font-medium text-gray-700">
        {label}
        {required ? (
          <span className="text-red-600" aria-hidden="true">
            {' '}
            *
          </span>
        ) : null}
      </label>
      {children({ id: controlId, 'aria-invalid': error ? true : undefined, 'aria-describedby': describedBy })}
      {hint && !error ? (
        <p id={hintId} className="text-xs text-gray-500">
          {hint}
        </p>
      ) : null}
      {hint && error ? (
        <p id={hintId} className="sr-only">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="text-sm text-red-600">
          {error}
        </p>
      ) : null}
    </div>
  )
}

/** Text input with label, hint and error. Props: label, hint, error, plus any <input> props. */
export function Input({ label, hint, error, id, className = '', ...props }) {
  return (
    <Field id={id} label={label} hint={hint} error={error} required={props.required}>
      {(aria) => <input className={controlClass(error, className)} {...aria} {...props} />}
    </Field>
  )
}

/** Password input with a show/hide toggle. Same props as Input. */
export function PasswordInput({ label, hint, error, id, className = '', ...props }) {
  const [visible, setVisible] = useState(false)
  return (
    <Field id={id} label={label} hint={hint} error={error} required={props.required}>
      {(aria) => (
        <div className="relative">
          <input
            type={visible ? 'text' : 'password'}
            className={controlClass(error, `pr-10 ${className}`)}
            {...aria}
            {...props}
          />
          <button
            type="button"
            onClick={() => setVisible((v) => !v)}
            className="absolute inset-y-0 right-0 flex items-center rounded-r-md px-3 text-gray-500 hover:text-gray-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            aria-label={visible ? 'Hide password' : 'Show password'}
            aria-pressed={visible}
            aria-controls={aria.id}
          >
            {visible ? <EyeOffIcon className="h-4 w-4" /> : <EyeIcon className="h-4 w-4" />}
          </button>
        </div>
      )}
    </Field>
  )
}

/** Multi-line text input. Props: label, hint, error, plus any <textarea> props. */
export function Textarea({ label, hint, error, id, className = '', rows = 4, ...props }) {
  return (
    <Field id={id} label={label} hint={hint} error={error} required={props.required}>
      {(aria) => <textarea rows={rows} className={controlClass(error, className)} {...aria} {...props} />}
    </Field>
  )
}

/**
 * Select. Props: label, hint, error, options [{value, label}], optional placeholder
 * (rendered as an empty first option), plus any <select> props.
 */
export function Select({ label, hint, error, id, options = [], placeholder, className = '', ...props }) {
  return (
    <Field id={id} label={label} hint={hint} error={error} required={props.required}>
      {(aria) => (
        <select className={controlClass(error, className)} {...aria} {...props}>
          {placeholder !== undefined ? <option value="">{placeholder}</option> : null}
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      )}
    </Field>
  )
}
