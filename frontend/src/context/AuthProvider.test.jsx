import { screen } from '@testing-library/react'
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

describe('AuthProvider session handling (with real routes)', () => {
  beforeEach(() => {
    vi.mocked(authService.me).mockReset()
    vi.mocked(authService.logout).mockReset()
    vi.mocked(authService.login).mockReset()
  })

  it('restores a valid stored session', async () => {
    tokenStorage.set('valid')
    vi.mocked(authService.me).mockResolvedValue(ADA)
    renderApp('/tasks')
    expect(await screen.findByRole('heading', { name: 'My Tasks' })).toBeInTheDocument()
  })

  it('an invalid stored token leads to /login with the session-expired message', async () => {
    tokenStorage.set('expired')
    vi.mocked(authService.me).mockRejectedValue(axiosError(401, { success: false, message: 'Token has expired', errors: null }))
    renderApp('/tasks')
    expect(await screen.findByText('Your session has expired, please sign in again.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(tokenStorage.get()).toBeNull()
  })

  it('after the session expires, signing in returns to the page the user was on', async () => {
    tokenStorage.set('expired')
    vi.mocked(authService.me).mockRejectedValue(axiosError(401, { success: false, message: 'expired', errors: null }))
    vi.mocked(authService.login).mockResolvedValue({ access_token: 'new', token_type: 'bearer', user: ADA })
    const user = userEvent.setup()
    renderApp('/projects/p-9')
    await screen.findByText('Your session has expired, please sign in again.')
    await user.type(screen.getByLabelText(/^email/i), 'ada@example.com')
    await user.type(screen.getByLabelText(/^password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Project p-9' })).toBeInTheDocument()
  })

  it.each([
    ['succeeds', () => Promise.resolve()],
    ['fails', () => Promise.reject(axiosError(401, { success: false, message: 'expired', errors: null }))],
  ])('logout shows the signed-out notice and clears the token when the API call %s', async (_, impl) => {
    tokenStorage.set('valid')
    vi.mocked(authService.me).mockResolvedValue(ADA)
    vi.mocked(authService.logout).mockImplementation(impl)
    const user = userEvent.setup()
    renderApp('/dashboard')

    await user.click(await screen.findByRole('button', { name: /open user menu/i }))
    await user.click(screen.getByRole('menuitem', { name: 'Log out' }))

    expect(await screen.findByText('You have been signed out.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(authService.logout).toHaveBeenCalledTimes(1)
    expect(tokenStorage.get()).toBeNull()
  })
})
