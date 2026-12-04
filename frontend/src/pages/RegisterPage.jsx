import { Link, useNavigate } from 'react-router-dom'

import { Alert, Button, Input, PasswordInput } from '../components/ui'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useForm } from '../hooks/useForm'
import AuthLayout from '../layouts/AuthLayout'
import { getApiError } from '../utils/errors'
import { ACCOUNT_CREATED } from '../utils/messages'
import { validateRegistration } from '../utils/validators'

export default function RegisterPage() {
  useDocumentTitle('Create account')
  const { register } = useAuth()
  const navigate = useNavigate()
  const form = useForm({ name: '', email: '', password: '', confirmPassword: '' })
  const { values, errors, formError, submitting } = form

  async function handleSubmit(event) {
    event.preventDefault()
    const validationErrors = validateRegistration(values)
    form.setErrors(validationErrors)
    form.setFormError('')
    if (Object.keys(validationErrors).length > 0) {
      form.focusFirstError(validationErrors)
      return
    }

    form.setSubmitting(true)
    try {
      const email = values.email.trim()
      await register({ name: values.name.trim(), email, password: values.password })
      navigate('/login', { state: { ...ACCOUNT_CREATED, email: email.toLowerCase() } })
    } catch (error) {
      const apiError = getApiError(error)
      if (apiError.status === 409) {
        // Duplicate email: show it on the email field.
        form.setErrors({ email: apiError.message })
        form.focusFirstError({ email: apiError.message })
      } else {
        form.setErrors(apiError.fieldErrors)
        form.setFormError(apiError.message)
      }
      form.setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Create your account"
      subtitle="It only takes a minute."
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-700 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form ref={form.formRef} onSubmit={handleSubmit} noValidate className="space-y-4" aria-label="Create account">
        {formError ? <Alert variant="error">{formError}</Alert> : null}

        <Input
          label="Name"
          name="name"
          autoComplete="name"
          autoFocus
          required
          maxLength={100}
          value={values.name}
          onChange={form.handleChange}
          error={errors.name}
        />
        <Input
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
          value={values.email}
          onChange={form.handleChange}
          error={errors.email}
        />
        <PasswordInput
          label="Password"
          name="password"
          autoComplete="new-password"
          required
          hint="At least 8 characters, including a letter and a digit."
          value={values.password}
          onChange={form.handleChange}
          error={errors.password}
        />
        <PasswordInput
          label="Confirm password"
          name="confirmPassword"
          autoComplete="new-password"
          required
          value={values.confirmPassword}
          onChange={form.handleChange}
          error={errors.confirmPassword}
        />
        <Button type="submit" fullWidth loading={submitting}>
          {submitting ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
    </AuthLayout>
  )
}
