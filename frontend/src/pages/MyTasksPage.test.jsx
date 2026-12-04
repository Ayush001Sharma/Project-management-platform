import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as taskService from '../services/taskService'
import { makeTask, taskPage } from '../test/fixtures'
import { MEMBER, renderPage } from '../test/renderPage'
import MyTasksPage from './MyTasksPage'

vi.mock('../services/taskService', () => ({ listTasks: vi.fn() }))

const lastParams = () => vi.mocked(taskService.listTasks).mock.calls.at(-1)[0]
const location = () => screen.getByTestId('location').textContent
const renderMyTasks = (route = '/tasks') => renderPage(<MyTasksPage />, { path: '/tasks', route, user: MEMBER })

describe('MyTasksPage', () => {
  beforeEach(() => {
    vi.mocked(taskService.listTasks)
      .mockReset()
      .mockImplementation((params) =>
        Promise.resolve(
          taskPage([makeTask({ title: `Task p${params.page}`, project: { id: 'p9', name: 'Mobile App' } })], {
            page: params.page,
            total: 25,
          }),
        ),
      )
  })

  it('defaults to "Assigned to me" with created-date descending sort', async () => {
    renderMyTasks()
    expect(await screen.findByText('Task p1')).toBeInTheDocument()
    expect(lastParams()).toEqual({
      search: '',
      status: '',
      priority: '',
      sort_by: 'created_at',
      order: 'desc',
      page: 1,
      limit: 10,
      assigned_to_me: true,
    })
    expect(screen.getByRole('radio', { name: 'Assigned to me' })).toHaveAttribute('aria-checked', 'true')
    // The project name is shown on each row.
    expect(screen.getByText('Mobile App')).toBeInTheDocument()
  })

  it('"All my projects" drops the assignee filter, syncs to the URL and resets the page', async () => {
    const user = userEvent.setup()
    renderMyTasks('/tasks?page=2')
    await screen.findByText('Task p2')
    await user.click(screen.getByRole('radio', { name: 'All my projects' }))
    await waitFor(() => expect(lastParams().assigned_to_me).toBeUndefined())
    expect(lastParams().page).toBe(1)
    expect(location()).toBe('/tasks?scope=all')
    expect(screen.getByRole('radio', { name: 'All my projects' })).toHaveAttribute('aria-checked', 'true')

    await user.click(screen.getByRole('radio', { name: 'Assigned to me' }))
    await waitFor(() => expect(lastParams().assigned_to_me).toBe(true))
    expect(location()).toBe('/tasks')
  })

  it('the segmented control works with the arrow keys', async () => {
    const user = userEvent.setup()
    renderMyTasks()
    await screen.findByText('Task p1')
    screen.getByRole('radio', { name: 'Assigned to me' }).focus()
    await user.keyboard('{ArrowRight}')
    expect(screen.getByRole('radio', { name: 'All my projects' })).toHaveFocus()
    await waitFor(() => expect(location()).toBe('/tasks?scope=all'))
  })

  it('sort, filters and pagination sync to the URL', async () => {
    const user = userEvent.setup()
    renderMyTasks()
    await screen.findByText('Task p1')
    await user.selectOptions(screen.getByLabelText('Sort by'), 'due_date')
    await user.selectOptions(screen.getByLabelText('Order'), 'asc')
    await user.selectOptions(screen.getByLabelText('Status'), 'In Progress')
    await waitFor(() =>
      expect(lastParams()).toMatchObject({ sort_by: 'due_date', order: 'asc', status: 'In Progress', page: 1 }),
    )
    await user.click(screen.getByRole('button', { name: 'Next page' }))
    await waitFor(() => expect(lastParams().page).toBe(2))
    expect(location()).toBe('/tasks?sort_by=due_date&order=asc&status=In+Progress&page=2')
  })

  it('keeps every change when several happen before the URL updates (regression)', async () => {
    renderMyTasks()
    await screen.findByText('Task p1')
    // Same tick: React Router has not committed the first navigation yet.
    act(() => {
      fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'due_date' } })
      fireEvent.change(screen.getByLabelText('Order'), { target: { value: 'asc' } })
      fireEvent.click(screen.getByRole('radio', { name: 'All my projects' }))
    })
    await waitFor(() => expect(location()).toBe('/tasks?sort_by=due_date&order=asc&scope=all'))
    await waitFor(() => expect(lastParams()).toMatchObject({ sort_by: 'due_date', order: 'asc', assigned_to_me: undefined }))
  })

  it('restores everything from the URL on load', async () => {
    renderMyTasks('/tasks?scope=all&sort_by=priority&order=asc&priority=High&page=3')
    await screen.findByText('Task p3')
    expect(lastParams()).toEqual({
      search: '',
      status: '',
      priority: 'High',
      sort_by: 'priority',
      order: 'asc',
      page: 3,
      limit: 10,
      assigned_to_me: undefined,
    })
    expect(screen.getByLabelText('Sort by')).toHaveValue('priority')
    expect(screen.getByLabelText('Order')).toHaveValue('asc')
  })

  it('shows "Nothing assigned to you" when there are no tasks and no filters', async () => {
    vi.mocked(taskService.listTasks).mockResolvedValue(taskPage([]))
    const user = userEvent.setup()
    renderMyTasks()
    expect(await screen.findByText('Nothing assigned to you')).toBeInTheDocument()
    expect(screen.queryByText('No tasks match your filters')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'See all tasks in my projects' }))
    await waitFor(() => expect(location()).toBe('/tasks?scope=all'))
    expect(await screen.findByText('No tasks in your projects yet')).toBeInTheDocument()
  })

  it('shows "No tasks match your filters" when filters exclude everything', async () => {
    vi.mocked(taskService.listTasks).mockResolvedValue(taskPage([]))
    renderMyTasks('/tasks?status=Completed')
    const empty = await screen.findByText('No tasks match your filters')
    expect(screen.queryByText('Nothing assigned to you')).not.toBeInTheDocument()
    expect(within(empty.parentElement).getByRole('button', { name: 'Clear filters' })).toBeInTheDocument()
  })
})
