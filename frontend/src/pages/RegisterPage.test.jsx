import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as authService from '../services/authService'
import { axiosError, renderApp } from '../test/renderApp'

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

async function fill(user, { name = 'Ada', email = 'Ada@Example.com', password = 'secret123', confirm = 'secret123' } = {}) {
  if (name) await user.type(screen.getByLabelText(/^name/i), name)
  if (email) await user.type(screen.getByLabelText(/^email/i), email)
  if (password) await user.type(screen.getByLabelText(/^password/i), password)
  if (confirm) await user.type(screen.getByLabelText(/^confirm password/i), confirm)
}

const submit = (user) => user.click(screen.getByRole('button', { name: 'Create account' }))

describe('RegisterPage', () => {
  beforeEach(() => {
    vi.mocked(authService.register).mockReset()
  })

  it('reports mismatched passwords without calling the API', async () => {
    const user = userEvent.setup()
    renderApp('/register')
    await fill(user, { confirm: 'secret124' })
    await submit(user)

    expect(screen.getByText('Passwords do not match')).toBeInTheDocument()
    expect(screen.getByLabelText(/^confirm password/i)).toHaveAttribute('aria-invalid', 'true')
    expect(authService.register).not.toHaveBeenCalled()
  })

  it('validates every field on submit', async () => {
    const user = userEvent.setup()
    renderApp('/register')
    await fill(user, { name: '', email: 'bad', password: 'abcdefgh', confirm: '' })
    await submit(user)

    expect(screen.getByText('Name is required')).toBeInTheDocument()
    expect(screen.getByText('Enter a valid email address')).toBeInTheDocument()
    expect(screen.getByText('Password must contain at least one letter and one digit')).toBeInTheDocument()
    expect(screen.getByText('Please confirm your password')).toBeInTheDocument()
    expect(screen.getByLabelText(/^name/i)).toHaveFocus()
  })

  it('registers and sends the user to login with a success message and their email', async () => {
    vi.mocked(authService.register).mockResolvedValue({ id: 'u1', name: 'Ada', email: 'ada@example.com' })
    const user = userEvent.setup()
    renderApp('/register')
    await fill(user, { name: '  Ada  ' })
    await submit(user)

    expect(authService.register).toHaveBeenCalledWith({ name: 'Ada', email: 'Ada@Example.com', password: 'secret123' })
    expect(await screen.findByText('Account created, please sign in.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(screen.getByLabelText(/^email/i)).toHaveValue('ada@example.com')
  })

  it('shows a duplicate email (409) on the email field', async () => {
    vi.mocked(authService.register).mockRejectedValue(
      axiosError(409, { success: false, message: 'Email is already registered', errors: null }),
    )
    const user = userEvent.setup()
    renderApp('/register')
    await fill(user)
    await submit(user)

    expect(await screen.findByText('Email is already registered')).toBeInTheDocument()
    expect(screen.getByLabelText(/^email/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it('maps backend 422 field errors onto the form', async () => {
    vi.mocked(authService.register).mockRejectedValue(
      axiosError(422, {
        success: false,
        message: 'Validation failed',
        errors: [{ field: 'password', message: 'Password must be at most 72 bytes' }],
      }),
    )
    const user = userEvent.setup()
    renderApp('/register')
    await fill(user)
    await submit(user)

    expect(await screen.findByText('Password must be at most 72 bytes')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Validation failed')
  })
})
