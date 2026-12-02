import { Link, useLocation, useNavigate } from 'react-router-dom'

import { Alert, Button, Input, PasswordInput } from '../components/ui'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useForm } from '../hooks/useForm'
import AuthLayout from '../layouts/AuthLayout'
import { getApiError } from '../utils/errors'
import { validateLogin } from '../utils/validators'

function targetAfterLogin(from) {
  if (!from?.pathname || from.pathname === '/login') return '/dashboard'
  return `${from.pathname}${from.search || ''}${from.hash || ''}`
}

export default function LoginPage() {
  useDocumentTitle('Sign in')
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const notice = location.state?.message ? location.state : null
  const form = useForm({ email: location.state?.email || '', password: '' })
  const { values, errors, formError, submitting } = form

  async function handleSubmit(event) {
    event.preventDefault()
    const validationErrors = validateLogin(values)
    form.setErrors(validationErrors)
    form.setFormError('')
    if (Object.keys(validationErrors).length > 0) {
      form.focusFirstError(validationErrors)
      return
    }

    form.setSubmitting(true)
    try {
      await login({ email: values.email.trim(), password: values.password })
      navigate(targetAfterLogin(location.state?.from), { replace: true })
    } catch (error) {
      const apiError = getApiError(error)
      form.setErrors(apiError.fieldErrors)
      form.setFormError(apiError.message)
      form.setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Sign in"
      subtitle="Welcome back. Sign in to continue."
      footer={
        <>
          Don&apos;t have an account?{' '}
          <Link to="/register" className="font-medium text-indigo-600 hover:text-indigo-700 hover:underline">
            Create one
          </Link>
        </>
      }
    >
      <form ref={form.formRef} onSubmit={handleSubmit} noValidate className="space-y-4" aria-label="Sign in">
        {notice && !formError ? <Alert variant={notice.variant || 'info'}>{notice.message}</Alert> : null}
        {formError ? <Alert variant="error">{formError}</Alert> : null}

        <Input
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          autoFocus
          required
          value={values.email}
          onChange={form.handleChange}
          error={errors.email}
        />
        <PasswordInput
          label="Password"
          name="password"
          autoComplete="current-password"
          required
          value={values.password}
          onChange={form.handleChange}
          error={errors.password}
        />
        <Button type="submit" fullWidth loading={submitting}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
    </AuthLayout>
  )
}
