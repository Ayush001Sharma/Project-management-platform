import { Link } from 'react-router-dom'

import DueDate from '../components/DueDate'
import PageHeader from '../components/PageHeader'
import StatCard from '../components/StatCard'
import { Card, EmptyState, ErrorState, PageLoader, StatusBadge } from '../components/ui'
import { focusRing } from '../components/ui/Button'
import { CheckSquareIcon, FolderIcon } from '../components/ui/icons'
import { useApiResource } from '../hooks/useApiResource'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import * as dashboardService from '../services/dashboardService'
import { formatDate } from '../utils/dates'

const linkButton = `inline-flex min-h-10 items-center rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 ${focusRing}`

export default function DashboardPage() {
  useDocumentTitle('Dashboard')
  const { user } = useAuth()
  const { data: stats, error, loading, reload } = useApiResource(({ signal }) => dashboardService.getStats({ signal }), [])

  return (
    <>
      <PageHeader title="Dashboard" description={`Welcome back, ${user?.name ?? ''}.`} />

      {loading && !stats ? <PageLoader label="Loading dashboard…" /> : null}
      {error && !loading ? (
        <Card>
          <ErrorState message={error.message} onRetry={reload} />
        </Card>
      ) : null}

      {stats && !error ? (
        <div className="space-y-6">
          <section aria-labelledby="stats-heading">
            <h2 id="stats-heading" className="sr-only">
              Statistics
            </h2>
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
              <StatCard label="Total Projects" value={stats.total_projects} />
              <StatCard
                label="Active Projects"
                value={stats.active_projects}
                hint="Projects with at least one task not completed"
              />
              <StatCard label="Total Tasks" value={stats.total_tasks} />
              <StatCard label="Completed Tasks" value={stats.completed_tasks} />
              <StatCard label="Pending Tasks" value={stats.pending_tasks} hint="Tasks in Todo or In Progress" />
            </dl>
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Recent projects" actions={stats.recent_projects.length ? <Link to="/projects" className="text-sm font-medium text-indigo-600 hover:underline">View all</Link> : null}>
              {stats.recent_projects.length === 0 ? (
                <EmptyState
                  icon={FolderIcon}
                  title="No projects yet"
                  message="Create a project, then invite teammates and add tasks."
                  action={
                    <Link to="/projects?new=1" className={linkButton}>
                      Create your first project
                    </Link>
                  }
                />
              ) : (
                <ul className="-my-2 divide-y divide-gray-100">
                  {stats.recent_projects.map((project) => (
                    <li key={project.id}>
                      <Link to={`/projects/${project.id}`} className={`block rounded-md py-3 hover:bg-gray-50 ${focusRing}`}>
                        <p className="truncate font-medium text-gray-900">{project.name}</p>
                        <p className="mt-0.5 text-xs text-gray-500">
                          {project.member_count} {project.member_count === 1 ? 'member' : 'members'} ·{' '}
                          {project.task_count} {project.task_count === 1 ? 'task' : 'tasks'} · Created{' '}
                          {formatDate(project.created_at)}
                        </p>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Recent tasks">
              {stats.recent_tasks.length === 0 ? (
                <EmptyState
                  icon={CheckSquareIcon}
                  title="No tasks yet"
                  message={
                    stats.total_projects === 0
                      ? 'Tasks live inside projects. Create a project to get started.'
                      : 'Open a project and add its first task.'
                  }
                  action={
                    stats.total_projects === 0 ? (
                      <Link to="/projects?new=1" className={linkButton}>
                        Create your first project
                      </Link>
                    ) : (
                      <Link to="/projects" className={linkButton}>
                        Go to projects
                      </Link>
                    )
                  }
                />
              ) : (
                <ul className="-my-2 divide-y divide-gray-100">
                  {stats.recent_tasks.map((task) => (
                    <li key={task.id}>
                      <Link to={`/tasks/${task.id}`} className={`block rounded-md py-3 hover:bg-gray-50 ${focusRing}`}>
                        <div className="flex items-start justify-between gap-3">
                          <p className="min-w-0 truncate font-medium text-gray-900">{task.title}</p>
                          <StatusBadge status={task.status} />
                        </div>
                        <p className="mt-0.5 flex flex-wrap gap-x-2 text-xs text-gray-500">
                          <span>{task.project.name}</span>
                          <span aria-hidden="true">·</span>
                          <DueDate value={task.due_date} status={task.status} />
                        </p>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      ) : null}
    </>
  )
}
