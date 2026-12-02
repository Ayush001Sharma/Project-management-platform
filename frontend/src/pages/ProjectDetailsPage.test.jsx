import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as projectService from '../services/projectService'
import * as taskService from '../services/taskService'
import { makeProjectDetail, makeTask, taskPage } from '../test/fixtures'
import { axiosError } from '../test/renderApp'
import { MEMBER, OWNER, deferred, renderPage } from '../test/renderPage'
import ProjectDetailsPage from './ProjectDetailsPage'

vi.mock('../services/projectService', () => ({
  getProject: vi.fn(),
  updateProject: vi.fn(),
  deleteProject: vi.fn(),
  addMember: vi.fn(),
  removeMember: vi.fn(),
}))
vi.mock('../services/taskService', () => ({ listProjectTasks: vi.fn(), createTask: vi.fn() }))

const forbidden = (message) => axiosError(403, { success: false, message, errors: { action: 'project:manage_members' } })

function renderDetails({ user = OWNER, route = '/projects/p1' } = {}) {
  return renderPage(<ProjectDetailsPage />, {
    path: '/projects/:projectId',
    route,
    user,
    extraRoutes: { '/projects': 'Projects list page' },
  })
}

/** The params object of the most recent listProjectTasks call. */
const lastTaskParams = () => vi.mocked(taskService.listProjectTasks).mock.calls.at(-1)[1]
const location = () => screen.getByTestId('location').textContent

describe('ProjectDetailsPage', () => {
  beforeEach(() => {
    vi.mocked(projectService.getProject).mockReset().mockResolvedValue(makeProjectDetail())
    vi.mocked(taskService.listProjectTasks).mockReset().mockResolvedValue(taskPage([makeTask()]))
    for (const fn of ['updateProject', 'deleteProject', 'addMember', 'removeMember']) {
      vi.mocked(projectService[fn]).mockReset()
    }
    vi.mocked(taskService.createTask).mockReset()
  })

  // --- header, summary and access ------------------------------------------------------------

  it('shows the project header and status summary', async () => {
    renderDetails()
    expect(await screen.findByRole('heading', { name: 'Website Redesign' })).toBeInTheDocument()
    expect(screen.getByText('Refresh the marketing site')).toBeInTheDocument()
    const summary = screen.getByRole('list', { name: 'Tasks by status' })
    expect(within(summary).getByText('Todo')).toBeInTheDocument()
    expect(within(summary).getByText('In Progress')).toBeInTheDocument()
    expect(within(summary).getByText('Completed')).toBeInTheDocument()
  })

  it.each([404, 403])('shows a friendly no-access page when loading returns %i', async (status) => {
    vi.mocked(projectService.getProject).mockRejectedValue(axiosError(status, { success: false, message: 'x', errors: null }))
    renderDetails()
    expect(await screen.findByText("Project not found or you don't have access")).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to projects' })).toHaveAttribute('href', '/projects')
  })

  // --- owner-only controls -------------------------------------------------------------------

  it('shows owner controls to the owner', async () => {
    renderDetails({ user: OWNER })
    await screen.findByRole('heading', { name: 'Website Redesign' })
    expect(screen.getByRole('button', { name: 'Edit project' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Delete project' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Add member' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: `Remove ${MEMBER.name}` })).toBeInTheDocument()
    // The owner row never has a Remove button.
    expect(screen.queryByRole('button', { name: `Remove ${OWNER.name}` })).not.toBeInTheDocument()
  })

  it('hides owner controls from a plain member', async () => {
    renderDetails({ user: MEMBER })
    await screen.findByRole('heading', { name: 'Website Redesign' })
    for (const name of ['Edit project', 'Delete project', 'Add member']) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
    }
    expect(screen.queryByRole('button', { name: /^Remove / })).not.toBeInTheDocument()
    // Members can still create tasks.
    expect(screen.getByRole('button', { name: 'New task' })).toBeInTheDocument()
  })

  it('a 403 from an action shows the backend message and keeps the page working', async () => {
    vi.mocked(projectService.removeMember).mockRejectedValue(forbidden('Only the project owner can manage project members'))
    const user = userEvent.setup()
    renderDetails()
    await user.click(await screen.findByRole('button', { name: `Remove ${MEMBER.name}` }))
    const dialog = screen.getByRole('dialog', { name: 'Remove member' })
    await user.click(within(dialog).getByRole('button', { name: 'Remove member' }))

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Only the project owner can manage project members')
    expect(screen.getByRole('heading', { name: 'Website Redesign' })).toBeInTheDocument()
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByText(MEMBER.email)).toBeInTheDocument()
  })

  // --- delete --------------------------------------------------------------------------------

  it('deletes after a confirmation that names the project, then goes to /projects', async () => {
    vi.mocked(projectService.deleteProject).mockResolvedValue()
    const user = userEvent.setup()
    renderDetails()
    await user.click(await screen.findByRole('button', { name: 'Delete project' }))
    const dialog = screen.getByRole('dialog', { name: 'Delete project' })
    expect(dialog).toHaveTextContent('Delete Website Redesign?')
    expect(dialog).toHaveTextContent('All of its 2 members will lose access and its 3 tasks will be permanently deleted')
    expect(projectService.deleteProject).not.toHaveBeenCalled()

    await user.click(within(dialog).getByRole('button', { name: 'Delete project' }))
    expect(projectService.deleteProject).toHaveBeenCalledWith('p1')
    expect(await screen.findByText('Projects list page')).toBeInTheDocument()
    expect(screen.getByText('Project "Website Redesign" was deleted')).toBeInTheDocument()
  })

  it('cancelling the delete confirmation does nothing', async () => {
    const user = userEvent.setup()
    renderDetails()
    await user.click(await screen.findByRole('button', { name: 'Delete project' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Cancel' }))
    expect(projectService.deleteProject).not.toHaveBeenCalled()
    expect(screen.getByRole('heading', { name: 'Website Redesign' })).toBeInTheDocument()
  })

  // --- members -------------------------------------------------------------------------------

  async function addMember(user, email) {
    const form = await screen.findByRole('form', { name: 'Add member' })
    await user.type(within(form).getByLabelText('Add member by email'), email)
    await user.click(within(form).getByRole('button', { name: 'Add member' }))
    return form
  }

  it('adds a member by email and refreshes the project', async () => {
    vi.mocked(projectService.addMember).mockResolvedValue({ id: 'n1', name: 'New Person', email: 'new@example.com' })
    const user = userEvent.setup()
    renderDetails()
    await addMember(user, 'New@Example.com')
    expect(projectService.addMember).toHaveBeenCalledWith('p1', { email: 'new@example.com' })
    expect(await screen.findByText('New Person was added to the project')).toBeInTheDocument()
    await waitFor(() => expect(projectService.getProject).toHaveBeenCalledTimes(2))
  })

  it('explains a 404 when adding an unknown email', async () => {
    vi.mocked(projectService.addMember).mockRejectedValue(axiosError(404, { success: false, message: 'User not found', errors: null }))
    const user = userEvent.setup()
    renderDetails()
    const form = await addMember(user, 'ghost@example.com')
    expect(await within(form).findByText(/No user with that email address/)).toBeInTheDocument()
  })

  it('explains a 409 when the user is already a member', async () => {
    vi.mocked(projectService.addMember).mockRejectedValue(
      axiosError(409, { success: false, message: 'User is already a member of this project', errors: null }),
    )
    const user = userEvent.setup()
    renderDetails()
    const form = await addMember(user, MEMBER.email)
    expect(await within(form).findByText('User is already a member of this project')).toBeInTheDocument()
  })

  it('validates the email before calling the API', async () => {
    const user = userEvent.setup()
    renderDetails()
    const form = await addMember(user, 'not-an-email')
    expect(within(form).getByText('Enter a valid email address')).toBeInTheDocument()
    expect(projectService.addMember).not.toHaveBeenCalled()
  })

  it('remove confirmation warns that tasks become unassigned, then refreshes members and tasks', async () => {
    vi.mocked(projectService.removeMember).mockResolvedValue()
    const user = userEvent.setup()
    renderDetails()
    await user.click(await screen.findByRole('button', { name: `Remove ${MEMBER.name}` }))
    const dialog = screen.getByRole('dialog', { name: 'Remove member' })
    expect(dialog).toHaveTextContent(`Tasks assigned to ${MEMBER.name} in this project will become unassigned`)
    await user.click(within(dialog).getByRole('button', { name: 'Remove member' }))

    expect(projectService.removeMember).toHaveBeenCalledWith('p1', MEMBER.id)
    await waitFor(() => expect(projectService.getProject).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(taskService.listProjectTasks).toHaveBeenCalledTimes(2))
  })

  // --- task list -----------------------------------------------------------------------------

  it('loads the first page with default params', async () => {
    renderDetails()
    expect(await screen.findByRole('link', { name: /Write copy/ })).toHaveAttribute('href', '/tasks/t1')
    expect(taskService.listProjectTasks).toHaveBeenCalledWith(
      'p1',
      { search: '', status: '', priority: '', page: 1, limit: 10 },
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    )
  })

  it('status and priority filters send params and sync to the URL', async () => {
    const user = userEvent.setup()
    renderDetails()
    await screen.findByRole('link', { name: /Write copy/ })

    await user.selectOptions(screen.getByLabelText('Status'), 'In Progress')
    await waitFor(() => expect(lastTaskParams()).toMatchObject({ status: 'In Progress', page: 1 }))
    await user.selectOptions(screen.getByLabelText('Priority'), 'High')
    await waitFor(() => expect(lastTaskParams()).toMatchObject({ status: 'In Progress', priority: 'High' }))
    expect(location()).toBe('/projects/p1?status=In+Progress&priority=High')
  })

  it('reads filters and page from the URL on load', async () => {
    renderDetails({ route: '/projects/p1?search=copy&status=Completed&priority=Low&page=2' })
    await waitFor(() =>
      expect(lastTaskParams()).toEqual({ search: 'copy', status: 'Completed', priority: 'Low', page: 2, limit: 10 }),
    )
    expect(screen.getByLabelText('Status')).toHaveValue('Completed')
    expect(screen.getByLabelText('Priority')).toHaveValue('Low')
    expect(screen.getByLabelText('Search tasks')).toHaveValue('copy')
  })

  it('pagination requests the next page and records it in the URL', async () => {
    vi.mocked(taskService.listProjectTasks).mockImplementation((id, params) =>
      Promise.resolve(taskPage([makeTask({ title: `Task on page ${params.page}` })], { page: params.page, total: 25 })),
    )
    const user = userEvent.setup()
    renderDetails()
    expect(await screen.findByText('Showing', { exact: false })).toHaveTextContent('Showing 1–10 of 25')
    await user.click(screen.getByRole('button', { name: 'Next page' }))
    expect(await screen.findByText('Task on page 2')).toBeInTheDocument()
    expect(lastTaskParams()).toMatchObject({ page: 2 })
    expect(location()).toBe('/projects/p1?page=2')

    // Changing a filter goes back to page 1.
    await user.selectOptions(screen.getByLabelText('Status'), 'Todo')
    await waitFor(() => expect(lastTaskParams()).toMatchObject({ status: 'Todo', page: 1 }))
    expect(location()).toBe('/projects/p1?status=Todo')
  })

  it('debounces search: one request for the whole word, not one per keystroke', async () => {
    const user = userEvent.setup()
    renderDetails()
    await screen.findByRole('link', { name: /Write copy/ })
    expect(taskService.listProjectTasks).toHaveBeenCalledTimes(1)

    await user.type(screen.getByLabelText('Search tasks'), 'login')
    await waitFor(() => expect(lastTaskParams()).toMatchObject({ search: 'login', page: 1 }), { timeout: 2000 })
    const searches = vi.mocked(taskService.listProjectTasks).mock.calls.map(([, params]) => params.search)
    expect(searches).toEqual(['', 'login'])
    expect(location()).toBe('/projects/p1?search=login')
  })

  it('ignores a stale response that arrives after a newer one', async () => {
    const responses = []
    vi.mocked(taskService.listProjectTasks).mockImplementation(() => {
      const d = deferred()
      responses.push(d)
      return d.promise
    })
    const user = userEvent.setup()
    renderDetails()
    await waitFor(() => expect(responses).toHaveLength(1))
    await act(async () => responses[0].resolve(taskPage([makeTask({ title: 'Initial task' })])))
    await screen.findByText('Initial task')

    await user.selectOptions(screen.getByLabelText('Status'), 'Todo') // request #2 (will be stale)
    await user.selectOptions(screen.getByLabelText('Status'), 'Completed') // request #3
    await waitFor(() => expect(responses).toHaveLength(3))

    await act(async () => responses[2].resolve(taskPage([makeTask({ id: 't3', title: 'Completed result' })])))
    expect(await screen.findByText('Completed result')).toBeInTheDocument()
    await act(async () => responses[1].resolve(taskPage([makeTask({ id: 't2', title: 'Stale todo result' })])))

    expect(screen.queryByText('Stale todo result')).not.toBeInTheDocument()
    expect(screen.getByText('Completed result')).toBeInTheDocument()
  })

  it('shows "No tasks yet" with a create action when the project has no tasks', async () => {
    vi.mocked(taskService.listProjectTasks).mockResolvedValue(taskPage([]))
    const user = userEvent.setup()
    renderDetails()
    expect(await screen.findByText('No tasks yet')).toBeInTheDocument()
    expect(screen.queryByText('No tasks match your filters')).not.toBeInTheDocument()
    const section = screen.getByText('No tasks yet').closest('section')
    await user.click(within(section).getAllByRole('button', { name: 'New task' }).at(-1))
    expect(screen.getByRole('dialog', { name: 'New task' })).toBeInTheDocument()
  })

  it('shows "No tasks match your filters" with a working Clear filters action', async () => {
    vi.mocked(taskService.listProjectTasks).mockImplementation((id, params) =>
      Promise.resolve(params.status ? taskPage([]) : taskPage([makeTask()])),
    )
    const user = userEvent.setup()
    renderDetails({ route: '/projects/p1?status=Completed' })
    expect(await screen.findByText('No tasks match your filters')).toBeInTheDocument()
    expect(screen.queryByText('No tasks yet')).not.toBeInTheDocument()

    const emptyState = screen.getByText('No tasks match your filters').parentElement
    await user.click(within(emptyState).getByRole('button', { name: 'Clear filters' }))
    expect(await screen.findByRole('link', { name: /Write copy/ })).toBeInTheDocument()
    expect(location()).toBe('/projects/p1')
  })

  it('shows overdue due dates with text, not only colour', async () => {
    vi.mocked(taskService.listProjectTasks).mockResolvedValue(
      taskPage([makeTask({ due_date: '2020-01-01T00:00:00Z', status: 'Todo' })]),
    )
    renderDetails()
    expect(await screen.findByText(/Overdue/)).toBeInTheDocument()
  })

  // --- create task ---------------------------------------------------------------------------

  it('creates a task, sending the due date as UTC and the chosen assignee', async () => {
    vi.mocked(taskService.createTask).mockResolvedValue(makeTask({ id: 'new' }))
    const user = userEvent.setup()
    renderDetails()
    await user.click((await screen.findAllByRole('button', { name: 'New task' }))[0])
    const dialog = screen.getByRole('dialog', { name: 'New task' })
    await user.type(within(dialog).getByLabelText(/^title/i), '  Draft brief ')
    await user.selectOptions(within(dialog).getByLabelText('Assignee'), MEMBER.id)
    await user.selectOptions(within(dialog).getByLabelText('Priority'), 'High')
    await user.type(within(dialog).getByLabelText('Due date'), '2026-12-24T17:30')
    await user.click(within(dialog).getByRole('button', { name: 'Create task' }))

    expect(taskService.createTask).toHaveBeenCalledWith('p1', {
      title: 'Draft brief',
      description: null,
      assignee_id: MEMBER.id,
      priority: 'High',
      due_date: new Date('2026-12-24T17:30').toISOString(),
    })
    expect(await screen.findByText('Task created')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(taskService.listProjectTasks).toHaveBeenCalledTimes(2)
  })

  it('shows a backend assignee error on the task form', async () => {
    vi.mocked(taskService.createTask).mockRejectedValue(
      axiosError(422, {
        success: false,
        message: 'Assignee must be a member of the project',
        errors: [{ field: 'assignee_id', message: 'Assignee must be a member of the project' }],
      }),
    )
    const user = userEvent.setup()
    renderDetails()
    await user.click((await screen.findAllByRole('button', { name: 'New task' }))[0])
    const dialog = screen.getByRole('dialog', { name: 'New task' })
    await user.type(within(dialog).getByLabelText(/^title/i), 'X')
    await user.selectOptions(within(dialog).getByLabelText('Assignee'), MEMBER.id)
    await user.click(within(dialog).getByRole('button', { name: 'Create task' }))
    expect(await within(dialog).findByText('Assignee must be a member of the project')).toBeInTheDocument()
    expect(within(dialog).getByLabelText('Assignee')).toHaveAttribute('aria-invalid', 'true')
  })
})
