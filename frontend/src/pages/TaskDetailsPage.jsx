import { useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'

import ApiErrorAlert from '../components/ApiErrorAlert'
import DueDate from '../components/DueDate'
import NoAccessState from '../components/NoAccessState'
import PageHeader from '../components/PageHeader'
import TaskEditModal from '../components/tasks/TaskEditModal'
import { Button, Card, ConfirmDialog, ErrorState, PageLoader, PriorityBadge, Select, StatusBadge } from '../components/ui'
import { ChevronLeftIcon, InfoIcon } from '../components/ui/icons'
import { useApiResource } from '../hooks/useApiResource'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useToast } from '../hooks/useToast'
import * as projectService from '../services/projectService'
import * as taskService from '../services/taskService'
import { formatDateTime } from '../utils/dates'
import { getApiError, getErrorDetails } from '../utils/errors'
import { canDeleteTask, canEditTask, isProjectOwner } from '../utils/permissions'
import { STATUS_OPTIONS } from '../utils/taskOptions'

export const READ_ONLY_NOTE = "Only the task's creator or assignee can edit this task."
export const TODO_ONLY_NOTE = 'Only tasks in Todo can be deleted. Move it back to Todo to delete it.'

function Note({ children }) {
  return (
    <p className="flex items-start gap-1.5 text-sm text-gray-600">
      <InfoIcon className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{children}</span>
    </p>
  )
}

function DetailRow({ label, children }) {
  return (
    <div className="py-2.5 sm:grid sm:grid-cols-3 sm:gap-4">
      <dt className="text-sm text-gray-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-gray-900 sm:col-span-2 sm:mt-0">{children}</dd>
    </div>
  )
}

export default function TaskDetailsPage() {
  const { taskId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { user } = useAuth()
  const toast = useToast()

  const taskResource = useApiResource(({ signal }) => taskService.getTask(taskId, { signal }), [taskId])
  const task = taskResource.data
  // The task does not include the project owner or members, so the project is loaded
  // too. Links from task lists pass the project id, so both requests run in parallel;
  // a direct visit has to wait for the task to learn its project.
  const projectId = task?.project.id ?? location.state?.projectId ?? null
  const projectResource = useApiResource(
    ({ signal }) => (projectId ? projectService.getProject(projectId, { signal }) : Promise.resolve(null)),
    [projectId],
  )
  const project = projectResource.data?.id === projectId ? projectResource.data : null

  const [pendingStatus, setPendingStatus] = useState(null)
  const [statusError, setStatusError] = useState(null)
  const [editOpen, setEditOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')
  useDocumentTitle(task?.title || 'Task')

  if (taskResource.loading && !task) return <PageLoader label="Loading task…" />
  const loadError = taskResource.error
  if (loadError && (loadError.status === 404 || loadError.status === 403)) {
    return (
      <NoAccessState
        what="Task"
        message="It may have been deleted, or you are not a member of its project."
        backTo="/tasks"
        backLabel="Back to My Tasks"
      />
    )
  }
  if (loadError && !task) {
    return (
      <Card>
        <ErrorState message={loadError.message} onRetry={taskResource.reload} />
      </Card>
    )
  }

  // UI hints only: the backend decides every action and its 403s are shown below.
  const editable = canEditTask(task, user)
  const owner = isProjectOwner(project, user)
  const deletable = canDeleteTask(task, project, user)

  async function changeStatus(next) {
    if (next === task.status || pendingStatus) return
    setPendingStatus(next) // the select shows the choice while saving; the task itself is unchanged
    setStatusError(null)
    try {
      const updated = await taskService.updateTask(task.id, { status: next })
      taskResource.setData(updated)
      toast.success(`Status changed to ${updated.status}`)
    } catch (error) {
      const apiError = getApiError(error)
      setStatusError({ message: apiError.message, details: getErrorDetails(error) })
    } finally {
      setPendingStatus(null) // on failure the control falls back to the saved status
    }
  }

  async function confirmDelete() {
    setDeleting(true)
    setDeleteError('')
    try {
      await taskService.deleteTask(task.id)
      toast.success(`Task "${task.title}" was deleted`)
      navigate(`/projects/${task.project.id}`, { replace: true })
    } catch (error) {
      const apiError = getApiError(error)
      setDeleteError(apiError.message)
      toast.error(apiError.message)
      setDeleting(false)
    }
  }

  return (
    <>
      <nav aria-label="Breadcrumb" className="mb-3">
        <Link
          to={`/projects/${task.project.id}`}
          className="inline-flex min-h-10 items-center gap-1 text-sm text-gray-600 hover:text-gray-900"
        >
          <ChevronLeftIcon className="h-4 w-4" />
          {task.project.name}
        </Link>
      </nav>

      <PageHeader
        title={task.title}
        actions={
          <>
            {editable ? (
              <Button variant="secondary" onClick={() => setEditOpen(true)}>
                Edit task
              </Button>
            ) : null}
            {deletable ? (
              <Button variant="danger" onClick={() => setDeleteOpen(true)}>
                Delete task
              </Button>
            ) : null}
          </>
        }
      />

      <div className="mb-6 space-y-2">
        {!editable ? <Note>{READ_ONLY_NOTE}</Note> : null}
        {owner && !deletable ? <Note>{TODO_ONLY_NOTE}</Note> : null}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Description" as="section" className="lg:col-span-2">
          {task.description ? (
            <p className="whitespace-pre-wrap break-words text-sm text-gray-800">{task.description}</p>
          ) : (
            <p className="text-sm text-gray-500">No description yet.</p>
          )}
        </Card>

        <Card title="Details" as="section">
          <div className="space-y-3 border-b border-gray-100 pb-4">
            {editable ? (
              <>
                <Select
                  label="Status"
                  name="status"
                  options={STATUS_OPTIONS}
                  value={pendingStatus ?? task.status}
                  disabled={Boolean(pendingStatus)}
                  aria-busy={pendingStatus ? true : undefined}
                  hint="To complete a task it needs an assignee, a title and a description."
                  onChange={(event) => changeStatus(event.target.value)}
                />
                {statusError ? <ApiErrorAlert message={statusError.message} details={statusError.details} /> : null}
              </>
            ) : (
              <div>
                <p className="text-sm text-gray-500">Status</p>
                <div className="mt-1">
                  <StatusBadge status={task.status} />
                </div>
              </div>
            )}
          </div>
          <dl className="divide-y divide-gray-100">
            <DetailRow label="Priority">
              <PriorityBadge priority={task.priority} />
            </DetailRow>
            <DetailRow label="Assignee">
              {task.assignee ? task.assignee.name : <span className="text-gray-500">Unassigned</span>}
            </DetailRow>
            <DetailRow label="Creator">{task.creator.name}</DetailRow>
            <DetailRow label="Project">
              <Link to={`/projects/${task.project.id}`} className="font-medium text-indigo-700 hover:underline">
                {task.project.name}
              </Link>
            </DetailRow>
            <DetailRow label="Due">
              <DueDate value={task.due_date} status={task.status} />
            </DetailRow>
            <DetailRow label="Created">
              <time dateTime={task.created_at}>{formatDateTime(task.created_at)}</time>
            </DetailRow>
            <DetailRow label="Updated">
              <time dateTime={task.updated_at}>{formatDateTime(task.updated_at)}</time>
            </DetailRow>
          </dl>
        </Card>
      </div>

      <TaskEditModal
        open={editOpen}
        task={task}
        members={project?.members}
        onClose={() => setEditOpen(false)}
        onSaved={(updated) => {
          setEditOpen(false)
          setStatusError(null)
          taskResource.setData(updated)
        }}
      />

      <ConfirmDialog
        open={deleteOpen}
        title="Delete task"
        confirmLabel="Delete task"
        busy={deleting}
        error={deleteError}
        onCancel={() => {
          setDeleteOpen(false)
          setDeleteError('')
        }}
        onConfirm={confirmDelete}
      >
        <p>
          Delete <strong>{task.title}</strong>? This cannot be undone.
        </p>
      </ConfirmDialog>
    </>
  )
}
