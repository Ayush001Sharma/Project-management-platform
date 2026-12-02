import { Link, useSearchParams } from 'react-router-dom'

import PageHeader from '../components/PageHeader'
import ProjectFormModal from '../components/projects/ProjectFormModal'
import { Button, Card, EmptyState, ErrorState, PageLoader } from '../components/ui'
import { focusRing } from '../components/ui/Button'
import { FolderIcon } from '../components/ui/icons'
import { useApiResource } from '../hooks/useApiResource'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import * as projectService from '../services/projectService'
import { formatDate } from '../utils/dates'

function plural(count, word) {
  return `${count} ${word}${count === 1 ? '' : 's'}`
}

function ProjectCard({ project }) {
  return (
    <li>
      <Link
        to={`/projects/${project.id}`}
        className={`flex h-full flex-col rounded-lg border border-gray-200 bg-white p-4 shadow-sm transition-shadow hover:shadow-md ${focusRing}`}
      >
        <h2 className="truncate text-base font-semibold text-gray-900">{project.name}</h2>
        <p className="mt-1 line-clamp-2 min-h-[2.5rem] text-sm text-gray-600">
          {project.description || <span className="text-gray-400">No description</span>}
        </p>
        <dl className="mt-4 grid grid-cols-2 gap-x-3 gap-y-1 text-xs text-gray-600">
          <div className="col-span-2 truncate">
            <dt className="inline">Owner: </dt>
            <dd className="inline font-medium text-gray-800">{project.owner.name}</dd>
          </div>
          <div>
            <dt className="sr-only">Members</dt>
            <dd>{plural(project.member_count, 'member')}</dd>
          </div>
          <div>
            <dt className="sr-only">Tasks</dt>
            <dd>{plural(project.task_count, 'task')}</dd>
          </div>
          <div className="col-span-2">
            <dt className="inline">Created </dt>
            <dd className="inline">
              <time dateTime={project.created_at}>{formatDate(project.created_at)}</time>
            </dd>
          </div>
        </dl>
      </Link>
    </li>
  )
}

export default function ProjectsPage() {
  useDocumentTitle('Projects')
  const [searchParams, setSearchParams] = useSearchParams()
  const modalOpen = searchParams.get('new') === '1'
  const { data: projects, error, loading, reload } = useApiResource(
    ({ signal }) => projectService.listProjects({ signal }),
    [],
  )

  // The modal's open state lives in the URL (?new=1), so "Create your first project"
  // links elsewhere in the app can open it directly.
  const setModalOpen = (open) =>
    setSearchParams(
      (params) => {
        const next = new URLSearchParams(params)
        if (open) next.set('new', '1')
        else next.delete('new')
        return next
      },
      { replace: !open },
    )

  const newProjectButton = <Button onClick={() => setModalOpen(true)}>New project</Button>

  return (
    <>
      <PageHeader
        title="Projects"
        description="Projects you are a member of."
        actions={projects?.length ? newProjectButton : null}
      />

      {loading && !projects ? <PageLoader label="Loading projects…" /> : null}
      {error ? (
        <Card>
          <ErrorState message={error.message} onRetry={reload} />
        </Card>
      ) : null}
      {projects && !error && projects.length === 0 ? (
        <Card>
          <EmptyState
            icon={FolderIcon}
            title="No projects yet"
            message="Projects you create, or are added to, will appear here."
            action={<Button onClick={() => setModalOpen(true)}>Create your first project</Button>}
          />
        </Card>
      ) : null}
      {projects && !error && projects.length > 0 ? (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-label="Projects">
          {projects.map((project) => (
            <ProjectCard key={project.id} project={project} />
          ))}
        </ul>
      ) : null}

      <ProjectFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSaved={() => {
          setModalOpen(false)
          reload()
        }}
      />
    </>
  )
}
