import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as projectService from '../services/projectService'
import { axiosError } from '../test/renderApp'
import { renderPage } from '../test/renderPage'
import ProjectsPage from './ProjectsPage'

vi.mock('../services/projectService', () => ({ listProjects: vi.fn(), createProject: vi.fn() }))

function listItem(overrides = {}) {
  return {
    id: 'p1',
    name: 'Website Redesign',
    description: 'Refresh the marketing site',
    owner: { id: 'owner-1', name: 'Olivia Owner' },
    created_at: '2026-11-10T09:00:00Z',
    updated_at: '2026-11-10T09:00:00Z',
    member_count: 3,
    task_count: 1,
    ...overrides,
  }
}

const renderProjects = (route = '/projects') => renderPage(<ProjectsPage />, { path: '/projects', route })

describe('ProjectsPage', () => {
  beforeEach(() => {
    vi.mocked(projectService.listProjects).mockReset()
    vi.mocked(projectService.createProject).mockReset()
  })

  it('renders a card per project', async () => {
    vi.mocked(projectService.listProjects).mockResolvedValue([
      listItem(),
      listItem({ id: 'p2', name: 'Mobile App', description: null, member_count: 1, task_count: 0 }),
    ])
    renderProjects()

    const cards = await screen.findAllByRole('listitem')
    expect(cards).toHaveLength(2)
    const first = within(cards[0])
    expect(first.getByRole('link')).toHaveAttribute('href', '/projects/p1')
    expect(first.getByText('Website Redesign')).toBeInTheDocument()
    expect(first.getByText('Refresh the marketing site')).toBeInTheDocument()
    expect(first.getByText('Olivia Owner')).toBeInTheDocument()
    expect(first.getByText('3 members')).toBeInTheDocument()
    expect(first.getByText('1 task')).toBeInTheDocument()
    expect(within(cards[1]).getByText('No description')).toBeInTheDocument()
    expect(within(cards[1]).getByText('0 tasks')).toBeInTheDocument()
  })

  it('shows an empty state whose action opens the create modal', async () => {
    vi.mocked(projectService.listProjects).mockResolvedValue([])
    const user = userEvent.setup()
    renderProjects()
    await user.click(await screen.findByRole('button', { name: 'Create your first project' }))
    expect(screen.getByRole('dialog', { name: 'New project' })).toBeInTheDocument()
  })

  it('opens the create modal from ?new=1', async () => {
    vi.mocked(projectService.listProjects).mockResolvedValue([])
    renderProjects('/projects?new=1')
    expect(await screen.findByRole('dialog', { name: 'New project' })).toBeInTheDocument()
  })

  it('validates the create form without calling the API', async () => {
    vi.mocked(projectService.listProjects).mockResolvedValue([listItem()])
    const user = userEvent.setup()
    renderProjects()
    await user.click(await screen.findByRole('button', { name: 'New project' }))
    const dialog = screen.getByRole('dialog', { name: 'New project' })

    await user.type(within(dialog).getByLabelText(/^name/i), '   ')
    await user.click(within(dialog).getByRole('button', { name: 'Create project' }))
    expect(within(dialog).getByText('Name is required')).toBeInTheDocument()
    expect(projectService.createProject).not.toHaveBeenCalled()
  })

  it('creates a project, refreshes the list, toasts and closes the modal', async () => {
    vi.mocked(projectService.listProjects)
      .mockResolvedValueOnce([listItem()])
      .mockResolvedValueOnce([listItem({ id: 'p3', name: 'Launch Plan' }), listItem()])
    vi.mocked(projectService.createProject).mockResolvedValue({ id: 'p3', name: 'Launch Plan' })
    const user = userEvent.setup()
    renderProjects()
    await user.click(await screen.findByRole('button', { name: 'New project' }))
    const dialog = screen.getByRole('dialog', { name: 'New project' })

    await user.type(within(dialog).getByLabelText(/^name/i), '  Launch Plan  ')
    await user.type(within(dialog).getByLabelText(/^description/i), 'Q1 launch')
    await user.click(within(dialog).getByRole('button', { name: 'Create project' }))

    expect(projectService.createProject).toHaveBeenCalledWith({ name: 'Launch Plan', description: 'Q1 launch' })
    expect(await screen.findByText('Launch Plan')).toBeInTheDocument()
    expect(screen.getByText('Project created')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(projectService.listProjects).toHaveBeenCalledTimes(2)
    expect(screen.getByTestId('location')).toHaveTextContent(/^\/projects$/)
  })

  it('shows a backend 422 on the field and keeps the modal open', async () => {
    vi.mocked(projectService.listProjects).mockResolvedValue([listItem()])
    vi.mocked(projectService.createProject).mockRejectedValue(
      axiosError(422, {
        success: false,
        message: 'Validation failed',
        errors: [{ field: 'name', message: 'String should have at most 100 characters' }],
      }),
    )
    const user = userEvent.setup()
    renderProjects()
    await user.click(await screen.findByRole('button', { name: 'New project' }))
    const dialog = screen.getByRole('dialog', { name: 'New project' })
    await user.type(within(dialog).getByLabelText(/^name/i), 'Valid locally')
    await user.click(within(dialog).getByRole('button', { name: 'Create project' }))

    expect(await within(dialog).findByText('String should have at most 100 characters')).toBeInTheDocument()
    expect(within(dialog).getByLabelText(/^name/i)).toHaveAttribute('aria-invalid', 'true')
    expect(within(dialog).getByRole('button', { name: 'Create project' })).toBeEnabled()
  })

  it('disables the submit button while saving (no double submit)', async () => {
    vi.mocked(projectService.listProjects).mockResolvedValue([listItem()])
    vi.mocked(projectService.createProject).mockReturnValue(new Promise(() => {}))
    const user = userEvent.setup()
    renderProjects()
    await user.click(await screen.findByRole('button', { name: 'New project' }))
    const dialog = screen.getByRole('dialog', { name: 'New project' })
    await user.type(within(dialog).getByLabelText(/^name/i), 'Once')
    await user.click(within(dialog).getByRole('button', { name: 'Create project' }))
    await user.click(within(dialog).getByRole('button', { name: 'Create project' }))
    expect(within(dialog).getByRole('button', { name: 'Create project' })).toBeDisabled()
    expect(projectService.createProject).toHaveBeenCalledTimes(1)
  })

  it('shows an error state with Retry', async () => {
    vi.mocked(projectService.listProjects)
      .mockRejectedValueOnce(Object.assign(new Error('Network Error'), { request: {} }))
      .mockResolvedValueOnce([listItem()])
    const user = userEvent.setup()
    renderProjects()
    expect(await screen.findByText(/Cannot reach the server/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByText('Website Redesign')).toBeInTheDocument()
  })
})
