import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as projectService from '../services/projectService'
import * as taskService from '../services/taskService'
import { makeProjectDetail, makeTask } from '../test/fixtures'
import { axiosError } from '../test/renderApp'
import { MEMBER, OWNER, deferred, renderPage } from '../test/renderPage'
import TaskDetailsPage, { READ_ONLY_NOTE, TODO_ONLY_NOTE } from './TaskDetailsPage'

vi.mock('../services/taskService', () => ({ getTask: vi.fn(), updateTask: vi.fn(), deleteTask: vi.fn() }))
vi.mock('../services/projectService', () => ({ getProject: vi.fn() }))

// The owner (OWNER) is neither the creator nor the assignee of this task.
const CREATOR = { id: 'creator-1', name: 'Cara Creator', email: 'cara@example.com' }
const ASSIGNEE = MEMBER
const OTHER = { id: 'other-1', name: 'Olga Other', email: 'olga@example.com' }

function task(overrides = {}) {
  return makeTask({
    title: 'Write copy',
    description: 'Line one\nLine two',
    creator: { id: CREATOR.id, name: CREATOR.name },
    assignee: { id: ASSIGNEE.id, name: ASSIGNEE.name },
    ...overrides,
  })
}

const project = makeProjectDetail({
  members: [OWNER, ASSIGNEE, CREATOR, OTHER].map((u, i) => ({
    id: u.id,
    name: u.name,
    email: u.email,
    joined_at: '2026-11-10T09:00:00Z',
    is_owner: i === 0,
  })),
})

function renderTask(user) {
  return renderPage(<TaskDetailsPage />, {
    path: '/tasks/:taskId',
    route: '/tasks/t1',
    user,
    extraRoutes: { '/projects/:projectId': 'Project page' },
  })
}

const completionError = axiosError(422, {
  success: false,
  message: 'Task cannot be marked as Completed',
  errors: [
    { field: 'assignee_id', message: 'Task must have an assignee' },
    { field: 'description', message: 'Task must have a description' },
  ],
})
const forbidden = axiosError(403, {
  success: false,
  message: 'Only the task creator or assignee can update this task',
  errors: { action: 'task:update' },
})

describe('TaskDetailsPage', () => {
  beforeEach(() => {
    vi.mocked(taskService.getTask).mockReset().mockResolvedValue(task())
    vi.mocked(taskService.updateTask).mockReset()
    vi.mocked(taskService.deleteTask).mockReset()
    vi.mocked(projectService.getProject).mockReset().mockResolvedValue(project)
  })

  // --- states --------------------------------------------------------------------------------

  it('shows a loader while the task loads', () => {
    vi.mocked(taskService.getTask).mockReturnValue(deferred().promise)
    renderTask(CREATOR)
    expect(screen.getByRole('status', { name: 'Loading task…' })).toBeInTheDocument()
  })

  it('shows an error with a working Retry', async () => {
    vi.mocked(taskService.getTask)
      .mockRejectedValueOnce(axiosError(500, { success: false, message: 'x', errors: null }))
      .mockResolvedValueOnce(task())
    const user = userEvent.setup()
    renderTask(CREATOR)
    await user.click(await screen.findByRole('button', { name: 'Retry' }))
    expect(await screen.findByRole('heading', { name: 'Write copy' })).toBeInTheDocument()
  })

  it.each([404, 403])('shows the no-access page for %i', async (status) => {
    vi.mocked(taskService.getTask).mockRejectedValue(axiosError(status, { success: false, message: 'x', errors: null }))
    renderTask(OTHER)
    expect(await screen.findByText("Task not found or you don't have access")).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to My Tasks' })).toHaveAttribute('href', '/tasks')
  })

  it('shows every detail, keeping line breaks in the description', async () => {
    renderTask(CREATOR)
    expect(await screen.findByRole('heading', { name: 'Write copy' })).toBeInTheDocument()
    const description = screen.getByText(/Line one/)
    expect(description.textContent).toBe('Line one\nLine two')
    expect(description).toHaveClass('whitespace-pre-wrap')
    const details = screen.getByRole('heading', { name: 'Details' }).closest('section')
    expect(within(details).getByText(CREATOR.name)).toBeInTheDocument()
    expect(within(details).getByText(ASSIGNEE.name)).toBeInTheDocument()
    expect(within(details).getByRole('link', { name: 'Website Redesign' })).toHaveAttribute('href', '/projects/p1')
    expect(within(details).getByText('Medium')).toBeInTheDocument()
    const breadcrumb = screen.getByRole('navigation', { name: 'Breadcrumb' })
    expect(within(breadcrumb).getByRole('link', { name: /Website Redesign/ })).toHaveAttribute('href', '/projects/p1')
  })

  it('shows "Unassigned" and an overdue indicator', async () => {
    vi.mocked(taskService.getTask).mockResolvedValue(task({ assignee: null, due_date: '2020-01-01T00:00:00Z' }))
    renderTask(CREATOR)
    expect(await screen.findByText('Unassigned')).toBeInTheDocument()
    expect(screen.getByText(/Overdue/)).toBeInTheDocument()
  })

  // --- permission-aware controls -------------------------------------------------------------

  it.each([
    ['creator', CREATOR],
    ['assignee', ASSIGNEE],
  ])('the %s can change status and edit', async (_, user) => {
    renderTask(user)
    expect(await screen.findByRole('combobox', { name: 'Status' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Edit task' })).toBeInTheDocument()
    expect(screen.queryByText(READ_ONLY_NOTE)).not.toBeInTheDocument()
    expect(screen.getByText('To complete a task it needs an assignee, a title and a description.')).toBeInTheDocument()
  })

  it('an unrelated member sees the task read-only', async () => {
    renderTask(OTHER)
    await screen.findByRole('heading', { name: 'Write copy' })
    expect(screen.queryByRole('combobox', { name: 'Status' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Edit task' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Delete task' })).not.toBeInTheDocument()
    expect(screen.getByText(READ_ONLY_NOTE)).toBeInTheDocument()
  })

  it('the project owner who is neither creator nor assignee cannot edit, but can delete a Todo task', async () => {
    renderTask(OWNER)
    expect(await screen.findByRole('button', { name: 'Delete task' })).toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Status' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Edit task' })).not.toBeInTheDocument()
    expect(screen.getByText(READ_ONLY_NOTE)).toBeInTheDocument()
    expect(screen.queryByText(TODO_ONLY_NOTE)).not.toBeInTheDocument()
  })

  it.each(['In Progress', 'Completed'])('the owner gets no Delete button (and a note) for a %s task', async (status) => {
    vi.mocked(taskService.getTask).mockResolvedValue(task({ status }))
    renderTask(OWNER)
    expect(await screen.findByText(TODO_ONLY_NOTE)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Delete task' })).not.toBeInTheDocument()
  })

  // --- status changes ------------------------------------------------------------------------

  it('changes status with a PATCH of only the status and updates after success', async () => {
    const save = deferred()
    vi.mocked(taskService.updateTask).mockReturnValue(save.promise)
    const user = userEvent.setup()
    renderTask(ASSIGNEE)
    const select = await screen.findByRole('combobox', { name: 'Status' })
    await user.selectOptions(select, 'In Progress')

    expect(taskService.updateTask).toHaveBeenCalledWith('t1', { status: 'In Progress' })
    expect(select).toBeDisabled() // saving
    const statusArea = () => screen.getByRole('heading', { name: 'Details' }).closest('section')
    expect(within(statusArea()).queryByText('Status changed to In Progress')).not.toBeInTheDocument()

    save.resolve(task({ status: 'In Progress', updated_at: '2026-12-01T10:00:00Z' }))
    expect(await screen.findByText('Status changed to In Progress')).toBeInTheDocument()
    expect(select).toHaveValue('In Progress')
    expect(select).toBeEnabled()
  })

  it('a 422 completion failure lists every unmet condition and reverts the control', async () => {
    vi.mocked(taskService.updateTask).mockRejectedValue(completionError)
    const user = userEvent.setup()
    renderTask(CREATOR)
    const select = await screen.findByRole('combobox', { name: 'Status' })
    await user.selectOptions(select, 'Completed')

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Task cannot be marked as Completed')
    const items = within(alert).getAllByRole('listitem').map((li) => li.textContent)
    expect(items).toEqual(['Task must have an assignee', 'Task must have a description'])
    expect(select).toHaveValue('Todo')
  })

  it('a 403 on a status change shows the server message and keeps the page', async () => {
    vi.mocked(taskService.updateTask).mockRejectedValue(forbidden)
    const user = userEvent.setup()
    renderTask(ASSIGNEE)
    await user.selectOptions(await screen.findByRole('combobox', { name: 'Status' }), 'In Progress')
    expect(await screen.findByRole('alert')).toHaveTextContent('Only the task creator or assignee can update this task')
    expect(screen.getByRole('heading', { name: 'Write copy' })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Status' })).toHaveValue('Todo')
  })

  // --- edit ----------------------------------------------------------------------------------

  async function openEdit(user, who = CREATOR) {
    renderTask(who)
    await user.click(await screen.findByRole('button', { name: 'Edit task' }))
    return screen.getByRole('dialog', { name: 'Edit task' })
  }

  it('the edit form is prefilled and sends only the changed fields', async () => {
    vi.mocked(taskService.updateTask).mockResolvedValue(task({ priority: 'High' }))
    const user = userEvent.setup()
    const dialog = await openEdit(user)
    expect(within(dialog).getByLabelText(/^title/i)).toHaveValue('Write copy')
    expect(within(dialog).getByLabelText('Assignee')).toHaveValue(ASSIGNEE.id)
    // Assignee choices are the project's members.
    const options = within(within(dialog).getByLabelText('Assignee')).getAllByRole('option').map((o) => o.textContent)
    expect(options).toEqual(['Unassigned', OWNER.name, ASSIGNEE.name, CREATOR.name, OTHER.name])

    await user.selectOptions(within(dialog).getByLabelText('Priority'), 'High')
    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }))

    expect(taskService.updateTask).toHaveBeenCalledWith('t1', { priority: 'High' })
    expect(await screen.findByText('Task updated')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('clearing fields sends explicit nulls for just those fields', async () => {
    vi.mocked(taskService.updateTask).mockResolvedValue(task({ assignee: null, description: null }))
    const user = userEvent.setup()
    const dialog = await openEdit(user)
    await user.selectOptions(within(dialog).getByLabelText('Assignee'), '')
    await user.clear(within(dialog).getByLabelText(/^description/i))
    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }))
    expect(taskService.updateTask).toHaveBeenCalledWith('t1', { assignee_id: null, description: null })
  })

  it('saving without changes sends nothing', async () => {
    const user = userEvent.setup()
    const dialog = await openEdit(user)
    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }))
    expect(taskService.updateTask).not.toHaveBeenCalled()
    expect(await screen.findByText('No changes to save')).toBeInTheDocument()
  })

  it('shows a backend assignee error on the field', async () => {
    vi.mocked(taskService.updateTask).mockRejectedValue(
      axiosError(422, {
        success: false,
        message: 'Assignee must be a member of the project',
        errors: [{ field: 'assignee_id', message: 'Assignee must be a member of the project' }],
      }),
    )
    const user = userEvent.setup()
    const dialog = await openEdit(user)
    await user.selectOptions(within(dialog).getByLabelText('Assignee'), OTHER.id)
    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }))
    const assignee = within(dialog).getByLabelText('Assignee')
    await waitFor(() => expect(assignee).toHaveAttribute('aria-invalid', 'true'))
    expect(within(dialog).getAllByText('Assignee must be a member of the project').length).toBeGreaterThan(0)
  })

  it('editing a Completed task so it breaks the rules lists every condition', async () => {
    vi.mocked(taskService.getTask).mockResolvedValue(task({ status: 'Completed' }))
    vi.mocked(taskService.updateTask).mockRejectedValue(completionError)
    const user = userEvent.setup()
    const dialog = await openEdit(user)
    await user.selectOptions(within(dialog).getByLabelText('Assignee'), '')
    await user.clear(within(dialog).getByLabelText(/^description/i))
    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }))
    const alert = await within(dialog).findByRole('alert')
    expect(within(alert).getAllByRole('listitem')).toHaveLength(2)
  })

  // --- delete --------------------------------------------------------------------------------

  it('the owner deletes a Todo task after confirming and returns to the project', async () => {
    vi.mocked(taskService.deleteTask).mockResolvedValue()
    const user = userEvent.setup()
    renderTask(OWNER)
    await user.click(await screen.findByRole('button', { name: 'Delete task' }))
    const dialog = screen.getByRole('dialog', { name: 'Delete task' })
    expect(dialog).toHaveTextContent('Delete Write copy?')
    await user.click(within(dialog).getByRole('button', { name: 'Delete task' }))
    expect(taskService.deleteTask).toHaveBeenCalledWith('t1')
    expect(await screen.findByText('Project page')).toBeInTheDocument()
    expect(screen.getByText('Task "Write copy" was deleted')).toBeInTheDocument()
  })

  it('a 403 on delete shows the server message in the dialog', async () => {
    vi.mocked(taskService.deleteTask).mockRejectedValue(
      axiosError(403, { success: false, message: 'Only tasks in Todo status can be deleted', errors: { action: 'task:delete' } }),
    )
    const user = userEvent.setup()
    renderTask(OWNER)
    await user.click(await screen.findByRole('button', { name: 'Delete task' }))
    const dialog = screen.getByRole('dialog', { name: 'Delete task' })
    await user.click(within(dialog).getByRole('button', { name: 'Delete task' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Only tasks in Todo status can be deleted')
    expect(screen.getByRole('heading', { name: 'Write copy' })).toBeInTheDocument()
  })
})
