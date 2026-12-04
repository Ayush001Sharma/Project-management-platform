import { Link } from 'react-router-dom'

import DueDate from '../DueDate'
import { PriorityBadge, StatusBadge } from '../ui'
import { focusRing } from '../ui/Button'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { formatDate } from '../../utils/dates'

/*
 * One column definition drives both layouts: a real <table> on md+ screens and
 * stacked cards on small ones. Only one layout is rendered at a time (chosen with
 * a media query), so there is no duplicated DOM for assistive tech or tests.
 */
// `width` sizes the desktop column; `cell` adds per-column cell classes. Badges never
// truncate (an ellipsis would hide the status); only the assignee name may.
const COLUMNS = [
  { key: 'status', header: 'Status', width: 'w-36', render: (task) => <StatusBadge status={task.status} /> },
  { key: 'priority', header: 'Priority', width: 'w-28', render: (task) => <PriorityBadge priority={task.priority} /> },
  {
    key: 'assignee',
    header: 'Assignee',
    cell: 'truncate',
    render: (task) => (task.assignee ? task.assignee.name : <span className="text-gray-500">Unassigned</span>),
  },
  { key: 'due', header: 'Due', width: 'w-36', render: (task) => <DueDate value={task.due_date} status={task.status} /> },
  {
    key: 'updated',
    header: 'Updated',
    width: 'w-32',
    render: (task) => <time dateTime={task.updated_at}>{formatDate(task.updated_at)}</time>,
  },
]

// Passing the project id lets the task page load the task and its project in parallel.
const linkState = (task) => ({ projectId: task.project.id })

function TaskTable({ tasks, showProject }) {
  return (
    <table className="w-full table-fixed text-left text-sm">
      <thead>
        <tr className="border-b border-gray-200 text-xs font-medium uppercase tracking-wide text-gray-500">
          <th scope="col" className="w-[30%] px-3 pb-2 font-medium">
            Title
          </th>
          {COLUMNS.map((column) => (
            <th key={column.key} scope="col" className={`px-3 pb-2 font-medium ${column.width ?? ''}`}>
              {column.header}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-gray-100">
        {tasks.map((task) => (
          <tr key={task.id} className="hover:bg-gray-50">
            <th scope="row" className="px-3 py-3 font-normal">
              <Link
                to={`/tasks/${task.id}`}
                state={linkState(task)}
                className={`flex min-h-10 items-center rounded font-medium text-gray-900 hover:text-indigo-700 hover:underline ${focusRing}`}
              >
                <span className="truncate">{task.title}</span>
              </Link>
              {showProject ? <span className="block truncate text-xs text-gray-500">{task.project.name}</span> : null}
            </th>
            {COLUMNS.map((column) => (
              <td key={column.key} className={`px-3 py-3 text-gray-700 ${column.cell ?? ''}`}>
                {column.render(task)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function TaskCards({ tasks, showProject }) {
  return (
    <ul className="divide-y divide-gray-100" aria-label="Tasks">
      {tasks.map((task) => (
        <li key={task.id}>
          <Link
            to={`/tasks/${task.id}`}
            state={linkState(task)}
            className={`block space-y-1.5 rounded-md px-3 py-3 text-sm hover:bg-gray-50 ${focusRing}`}
          >
            <span className="block font-medium text-gray-900">{task.title}</span>
            {showProject ? <span className="block text-xs text-gray-500">{task.project.name}</span> : null}
            <span className="flex flex-wrap items-center gap-2">
              {COLUMNS.slice(0, 2).map((column) => (
                <span key={column.key}>{column.render(task)}</span>
              ))}
            </span>
            {COLUMNS.slice(2).map((column) => (
              <span key={column.key} className="block text-gray-700">
                <span className="text-gray-500">{column.header}: </span>
                {column.render(task)}
              </span>
            ))}
          </Link>
        </li>
      ))}
    </ul>
  )
}

/**
 * Task rows: a table on md+ screens, cards on small screens.
 * @param {Array} tasks Task objects from the API
 * @param {boolean} [showProject] show the project name under each title
 */
export default function TaskList({ tasks, showProject = false }) {
  const isDesktop = useMediaQuery('(min-width: 768px)')
  return isDesktop ? <TaskTable tasks={tasks} showProject={showProject} /> : <TaskCards tasks={tasks} showProject={showProject} />
}
