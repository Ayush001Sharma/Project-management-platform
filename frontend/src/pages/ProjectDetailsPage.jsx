import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import NoAccessState from '../components/NoAccessState'
import PageHeader from '../components/PageHeader'
import MembersSection from '../components/projects/MembersSection'
import ProjectFormModal from '../components/projects/ProjectFormModal'
import ProjectTasksSection from '../components/tasks/ProjectTasksSection'
import { Button, Card, ConfirmDialog, ErrorState, PageLoader, StatusBadge } from '../components/ui'
import { ChevronLeftIcon } from '../components/ui/icons'
import { useApiResource } from '../hooks/useApiResource'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useToast } from '../hooks/useToast'
import * as projectService from '../services/projectService'
import { formatDate } from '../utils/dates'
import { getApiError } from '../utils/errors'
import { isProjectOwner } from '../utils/permissions'
import { TASK_STATUSES } from '../utils/taskOptions'

function ProjectSummary({ project }) {
  const { total, by_status: byStatus } = project.task_summary
  return (
    <Card>
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-gray-500">Owner</dt>
          <dd className="mt-0.5 truncate font-medium text-gray-900">{project.owner.name}</dd>
        </div>
        <div>
          <dt className="text-gray-500">Created</dt>
          <dd className="mt-0.5 font-medium text-gray-900">
            <time dateTime={project.created_at}>{formatDate(project.created_at)}</time>
          </dd>
        </div>
        <div>
          <dt className="text-gray-500">Members</dt>
          <dd className="mt-0.5 font-medium text-gray-900">{project.members.length}</dd>
        </div>
        <div>
          <dt className="text-gray-500">Tasks</dt>
          <dd className="mt-0.5 font-medium text-gray-900">{total}</dd>
        </div>
      </dl>
      <ul className="mt-4 flex flex-wrap gap-2" aria-label="Tasks by status">
        {TASK_STATUSES.map((status) => (
          <li key={status} className="flex items-center gap-1.5 text-sm text-gray-700">
            <StatusBadge status={status} />
            <span>{byStatus[status] ?? 0}</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

export default function ProjectDetailsPage() {
  const { projectId } = useParams()
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const { data: project, error, loading, reload } = useApiResource(
    ({ signal }) => projectService.getProject(projectId, { signal }),
    [projectId],
  )
  // Bumped when members change, so the task list refetches (assignees may be cleared).
  const [tasksVersion, setTasksVersion] = useState(0)
  const [editOpen, setEditOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')
  useDocumentTitle(project?.name || 'Project')

  if (loading && !project) return <PageLoader label="Loading project…" />
  if (error && (error.status === 404 || error.status === 403)) return <NoAccessState />
  if (error && !project) {
    return (
      <Card>
        <ErrorState message={error.message} onRetry={reload} />
      </Card>
    )
  }

  // Owner-only controls are a UI hint; the backend authorizes every action.
  const isOwner = isProjectOwner(project, user)

  async function confirmDelete() {
    setDeleting(true)
    setDeleteError('')
    try {
      await projectService.deleteProject(project.id)
      toast.success(`Project "${project.name}" was deleted`)
      navigate('/projects', { replace: true })
    } catch (err) {
      const apiError = getApiError(err)
      setDeleteError(apiError.message)
      toast.error(apiError.message)
      setDeleting(false)
    }
  }

  return (
    <>
      <Link to="/projects" className="mb-3 inline-flex min-h-10 items-center gap-1 text-sm text-gray-600 hover:text-gray-900">
        <ChevronLeftIcon className="h-4 w-4" />
        Projects
      </Link>
      <PageHeader
        title={project.name}
        description={project.description || undefined}
        actions={
          isOwner ? (
            <>
              <Button variant="secondary" onClick={() => setEditOpen(true)}>
                Edit project
              </Button>
              <Button variant="danger" onClick={() => setDeleteOpen(true)}>
                Delete project
              </Button>
            </>
          ) : null
        }
      />

      <div className="space-y-6">
        <ProjectSummary project={project} />
        <ProjectTasksSection
          project={project}
          refreshKey={tasksVersion}
          onTaskCreated={reload}
        />
        <MembersSection
          project={project}
          isOwner={isOwner}
          onChanged={() => {
            reload()
            setTasksVersion((v) => v + 1)
          }}
        />
      </div>

      <ProjectFormModal
        open={editOpen}
        project={project}
        onClose={() => setEditOpen(false)}
        onSaved={() => {
          setEditOpen(false)
          reload()
        }}
      />

      <ConfirmDialog
        open={deleteOpen}
        title="Delete project"
        confirmLabel="Delete project"
        busy={deleting}
        error={deleteError}
        onCancel={() => {
          setDeleteOpen(false)
          setDeleteError('')
        }}
        onConfirm={confirmDelete}
      >
        <p>
          Delete <strong>{project.name}</strong>?
        </p>
        <p>
          All of its {project.members.length} {project.members.length === 1 ? 'member' : 'members'} will lose access and its{' '}
          {project.task_summary.total} {project.task_summary.total === 1 ? 'task' : 'tasks'} will be permanently deleted. This
          cannot be undone.
        </p>
      </ConfirmDialog>
    </>
  )
}
