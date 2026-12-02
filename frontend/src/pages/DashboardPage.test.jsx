import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as dashboardService from '../services/dashboardService'
import { makeTask } from '../test/fixtures'
import { axiosError } from '../test/renderApp'
import { deferred, renderPage } from '../test/renderPage'
import DashboardPage from './DashboardPage'

vi.mock('../services/dashboardService', () => ({ getStats: vi.fn() }))

const EMPTY = {
  total_projects: 0,
  active_projects: 0,
  total_tasks: 0,
  completed_tasks: 0,
  pending_tasks: 0,
  recent_projects: [],
  recent_tasks: [],
}

const POPULATED = {
  total_projects: 4,
  active_projects: 2,
  total_tasks: 9,
  completed_tasks: 5,
  pending_tasks: 4,
  recent_projects: [
    {
      id: 'p1',
      name: 'Website Redesign',
      description: null,
      owner: { id: 'owner-1', name: 'Olivia Owner' },
      created_at: '2026-11-10T09:00:00Z',
      updated_at: '2026-11-10T09:00:00Z',
      member_count: 3,
      task_count: 7,
    },
  ],
  recent_tasks: [makeTask({ id: 't9', title: 'Ship it', status: 'In Progress', project: { id: 'p2', name: 'Launch Plan' } })],
}

const renderDashboard = () => renderPage(<DashboardPage />, { path: '/dashboard', route: '/dashboard' })

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.mocked(dashboardService.getStats).mockReset()
  })

  it('shows a loader while loading', () => {
    vi.mocked(dashboardService.getStats).mockReturnValue(deferred().promise)
    renderDashboard()
    expect(screen.getByRole('status', { name: 'Loading dashboard…' })).toBeInTheDocument()
    expect(screen.getByText('Welcome back, Olivia Owner.')).toBeInTheDocument()
  })

  it('shows an error with a working Retry', async () => {
    vi.mocked(dashboardService.getStats)
      .mockRejectedValueOnce(axiosError(500, { success: false, message: 'boom', errors: null }))
      .mockResolvedValueOnce(POPULATED)
    const user = userEvent.setup()
    renderDashboard()

    expect(await screen.findByText('Something went wrong. Please try again later.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByText('Website Redesign')).toBeInTheDocument()
    expect(dashboardService.getStats).toHaveBeenCalledTimes(2)
  })

  it('shows empty states with a create-project action', async () => {
    vi.mocked(dashboardService.getStats).mockResolvedValue(EMPTY)
    renderDashboard()

    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
    expect(screen.getByText('No tasks yet')).toBeInTheDocument()
    const links = screen.getAllByRole('link', { name: 'Create your first project' })
    expect(links[0]).toHaveAttribute('href', '/projects?new=1')
  })

  it('shows the statistics and recent items', async () => {
    vi.mocked(dashboardService.getStats).mockResolvedValue(POPULATED)
    renderDashboard()

    const stat = async (label) => (await screen.findByText(label)).closest('div')
    expect(within(await stat('Total Projects')).getByText('4')).toBeInTheDocument()
    expect(within(await stat('Active Projects')).getByText('2')).toBeInTheDocument()
    expect(within(await stat('Total Tasks')).getByText('9')).toBeInTheDocument()
    expect(within(await stat('Completed Tasks')).getByText('5')).toBeInTheDocument()
    expect(within(await stat('Pending Tasks')).getByText('4')).toBeInTheDocument()
    // Definitions are visible, not only in a tooltip.
    expect(screen.getByText('Projects with at least one task not completed')).toBeInTheDocument()
    expect(screen.getByText('Tasks in Todo or In Progress')).toBeInTheDocument()

    expect(screen.getByRole('link', { name: /Website Redesign/ })).toHaveAttribute('href', '/projects/p1')
    expect(screen.getByText(/3 members · 7 tasks/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Ship it/ })).toHaveAttribute('href', '/tasks/t9')
  })
})
