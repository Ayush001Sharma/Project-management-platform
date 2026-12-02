import { Link } from 'react-router-dom'

import DueDate from '../DueDate'
import { PriorityBadge, StatusBadge } from '../ui'
import { focusRing } from '../ui/Button'
import { formatDate } from '../../utils/dates'

const COLUMNS = 'md:grid-cols-[minmax(0,2.4fr)_8.5rem_6.5rem_minmax(0,1fr)_minmax(0,1.1fr)_6.5rem]'

/**
 * Task rows. One DOM for every width: a column layout with a header on md+,
 * stacked cards (with inline labels) on small screens. Each row links to the task.
 * @param {Array} tasks Task objects from the API
 * @param {boolean} [showProject] also show the project name under the title
 */
export default function TaskList({ tasks, showProject = false }) {
  return (
    <div>
      <div
        className={`hidden gap-4 border-b border-gray-200 px-3 pb-2 text-xs font-medium uppercase tracking-wide text-gray-500 md:grid ${COLUMNS}`}
        aria-hidden="true"
      >
        <span>Title</span>
        <span>Status</span>
        <span>Priority</span>
        <span>Assignee</span>
        <span>Due</span>
        <span>Updated</span>
      </div>
      <ul className="divide-y divide-gray-100" aria-label="Tasks">
        {tasks.map((task) => (
          <li key={task.id}>
            <Link
              to={`/tasks/${task.id}`}
              className={`grid gap-x-4 gap-y-1.5 rounded-md px-3 py-3 text-sm hover:bg-gray-50 md:items-center ${COLUMNS} ${focusRing}`}
            >
              <span className="min-w-0">
                <span className="block truncate font-medium text-gray-900">{task.title}</span>
                {showProject ? <span className="block truncate text-xs text-gray-500">{task.project.name}</span> : null}
              </span>
              <span className="flex flex-wrap items-center gap-2 md:contents">
                <span>
                  <span className="sr-only">Status: </span>
                  <StatusBadge status={task.status} />
                </span>
                <span>
                  <PriorityBadge priority={task.priority} />
                </span>
              </span>
              <span className="min-w-0 truncate text-gray-700">
                <span className="text-gray-500 md:sr-only">Assignee: </span>
                {task.assignee ? task.assignee.name : <span className="text-gray-400">Unassigned</span>}
              </span>
              <span className="text-gray-700">
                <span className="text-gray-500 md:sr-only">Due: </span>
                <DueDate value={task.due_date} status={task.status} />
              </span>
              <span className="text-gray-500">
                <span className="md:sr-only">Updated </span>
                <time dateTime={task.updated_at}>{formatDate(task.updated_at)}</time>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
