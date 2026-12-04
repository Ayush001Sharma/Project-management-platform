import { useCallback, useRef, useState } from 'react'

/**
 * Minimal form state: values, field errors, a form-level error and a submitting flag.
 * Editing a field clears its error. `focusFirstError` moves focus to the first
 * invalid field (by the `name` attribute) inside the form.
 */
export function useForm(initialValues) {
  const [values, setValues] = useState(initialValues)
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const formRef = useRef(null)

  const handleChange = useCallback((event) => {
    const { name, value } = event.target
    setValues((current) => ({ ...current, [name]: value }))
    setErrors((current) => {
      if (!current[name]) return current
      const next = { ...current }
      delete next[name]
      return next
    })
  }, [])

  const focusFirstError = useCallback((fieldErrors) => {
    const form = formRef.current
    if (!form) return
    const firstInvalid = Array.from(form.elements).find((el) => el.name && fieldErrors[el.name])
    firstInvalid?.focus()
  }, [])

  return {
    values,
    errors,
    setErrors,
    formError,
    setFormError,
    submitting,
    setSubmitting,
    handleChange,
    focusFirstError,
    formRef,
  }
}
