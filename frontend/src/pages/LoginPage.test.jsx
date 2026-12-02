import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as authService from '../services/authService'
import { axiosError, renderApp } from '../test/renderApp'
import { tokenStorage } from '../utils/tokenStorage'

vi.mock('../services/authService', () => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
  me: vi.fn(),
}))
// Pages reached after login load data; keep the tests offline.
vi.mock('../services/dashboardService', () => ({ getStats: vi.fn(() => new Promise(() => {})) }))
vi.mock('../services/projectService', () => ({
  getProject: vi.fn((id) =>
    Promise.resolve({
      id,
      name: `Project ${id}`,
      description: null,
      owner: { id: 'u1', name: 'Ada Lovelace' },
      created_at: '2026-12-01T10:00:00Z',
      updated_at: '2026-12-01T10:00:00Z',
      members: [],
      task_summary: { total: 0, by_status: { Todo: 0, 'In Progress': 0, Completed: 0 } },
    }),
  ),
}))
vi.mock('../services/taskService', () => {
  const emptyPage = () => Promise.resolve({ items: [], page: 1, limit: 10, total: 0, total_pages: 0 })
  return { listProjectTasks: vi.fn(emptyPage), listTasks: vi.fn(emptyPage) }
})

const ADA = { id: 'u1', name: 'Ada Lovelace', email: 'ada@example.com', created_at: '2026-12-01T10:00:00Z' }

async function fillAndSubmit(user, { email = 'ada@example.com', password = 'secret123' } = {}) {
  if (email) await user.type(screen.getByLabelText(/^email/i), email)
  if (password) await user.type(screen.getByLabelText(/^password/i), password)
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
}

describe('LoginPage', () => {
  beforeEach(() => {
    vi.mocked(authService.login).mockReset()
  })

  it('shows validation errors and does not call the API for an empty form', async () => {
    const user = userEvent.setup()
    renderApp('/login')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(screen.getByText('Email is required')).toBeInTheDocument()
    expect(screen.getByText('Password is required')).toBeInTheDocument()
    expect(screen.getByLabelText(/^email/i)).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText(/^email/i)).toHaveFocus()
    expect(authService.login).not.toHaveBeenCalled()
  })

  it('rejects an invalid email before calling the API', async () => {
    const user = userEvent.setup()
    renderApp('/login')
    await fillAndSubmit(user, { email: 'not-an-email' })
    expect(screen.getByText('Enter a valid email address')).toBeInTheDocument()
    expect(authService.login).not.toHaveBeenCalled()
  })

  it('logs in, stores the token and goes to the dashboard', async () => {
    vi.mocked(authService.login).mockResolvedValue({ access_token: 'tok', token_type: 'bearer', user: ADA })
    const user = userEvent.setup()
    renderApp('/login')
    await fillAndSubmit(user, { email: '  ada@example.com ' })

    expect(authService.login).toHaveBeenCalledWith({ email: 'ada@example.com', password: 'secret123' })
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    expect(screen.getByText('Welcome back, Ada Lovelace.')).toBeInTheDocument()
    expect(tokenStorage.get()).toBe('tok')
  })

  it('returns the user to the page they originally requested', async () => {
    vi.mocked(authService.login).mockResolvedValue({ access_token: 'tok', token_type: 'bearer', user: ADA })
    const user = userEvent.setup()
    renderApp('/projects/abc-123')

    // ProtectedRoute bounced us to the login page...
    await fillAndSubmit(user)
    // ...and logging in brings us back.
    expect(await screen.findByRole('heading', { name: 'Project abc-123' })).toBeInTheDocument()
  })

  it('shows the backend error message when credentials are wrong', async () => {
    vi.mocked(authService.login).mockRejectedValue(
      axiosError(401, { success: false, message: 'Invalid email or password', errors: null }),
    )
    const user = userEvent.setup()
    renderApp('/login')
    await fillAndSubmit(user, { password: 'wrongpass1' })

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password')
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled()
    expect(tokenStorage.get()).toBeNull()
  })

  it('shows a friendly message when the server cannot be reached', async () => {
    const networkError = new Error('Network Error')
    networkError.request = {}
    vi.mocked(authService.login).mockRejectedValue(networkError)
    const user = userEvent.setup()
    renderApp('/login')
    await fillAndSubmit(user)
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server')
  })

  it('disables the button and shows a loading state while signing in', async () => {
    let resolveLogin
    vi.mocked(authService.login).mockImplementation(() => new Promise((resolve) => (resolveLogin = resolve)))
    const user = userEvent.setup()
    renderApp('/login')
    await fillAndSubmit(user)

    const button = screen.getByRole('button', { name: 'Signing in…' })
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
    resolveLogin({ access_token: 'tok', token_type: 'bearer', user: ADA })
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Dashboard' })).toBeInTheDocument())
  })

  it('toggles password visibility', async () => {
    const user = userEvent.setup()
    renderApp('/login')
    const input = screen.getByLabelText(/^password/i)
    expect(input).toHaveAttribute('type', 'password')
    await user.click(screen.getByRole('button', { name: 'Show password' }))
    expect(input).toHaveAttribute('type', 'text')
    await user.click(screen.getByRole('button', { name: 'Hide password' }))
    expect(input).toHaveAttribute('type', 'password')
  })
})
