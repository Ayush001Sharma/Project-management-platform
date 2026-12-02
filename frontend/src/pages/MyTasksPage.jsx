import { Link } from 'react-router-dom'

import PageHeader from '../components/PageHeader'
import TaskListPanel from '../components/tasks/TaskListPanel'
import { Button, Card } from '../components/ui'
import { focusRing } from '../components/ui/Button'
import SegmentedControl from '../components/ui/SegmentedControl'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useTaskListQuery } from '../hooks/useTaskListQuery'
import * as taskService from '../services/taskService'

const SCOPES = [
  { value: 'assigned', label: 'Assigned to me' },
  { value: 'all', label: 'All my projects' },
]

/** My Tasks: tasks assigned to me (default) or every task in my projects. State lives in the URL. */
export default function MyTasksPage() {
  useDocumentTitle('My Tasks')
  // One query instance owns every list param (scope included), so quick successive
  // changes never overwrite each other.
  const query = useTaskListQuery({ withSort: true })
  const scope = query.getParam('scope') === 'all' ? 'all' : 'assigned'
  const setScope = (next) => query.setParam('scope', next === 'all' ? 'all' : '')

  const emptyState =
    scope === 'assigned'
      ? {
          title: 'Nothing assigned to you',
          message: 'Tasks assigned to you in any of your projects will appear here.',
          action: (
            <Button variant="secondary" onClick={() => setScope('all')}>
              See all tasks in my projects
            </Button>
          ),
        }
      : {
          title: 'No tasks in your projects yet',
          message: 'Open a project to add its first task.',
          action: (
            <Link
              to="/projects"
              className={`inline-flex min-h-10 items-center rounded-md bg-indigo-600 px-4 text-sm font-medium text-white hover:bg-indigo-700 ${focusRing}`}
            >
              Go to projects
            </Link>
          ),
        }

  return (
    <>
      <PageHeader title="My Tasks" description="Tasks across every project you are a member of." />
      <Card>
        <div className="space-y-4">
          <SegmentedControl label="Which tasks" options={SCOPES} value={scope} onChange={setScope} />
          <TaskListPanel
            query={query}
            fetchPage={(params, options) =>
              taskService.listTasks({ ...params, assigned_to_me: scope === 'assigned' ? true : undefined }, options)
            }
            deps={[scope]}
            showProject
            withSort
            emptyState={emptyState}
          />
        </div>
      </Card>
    </>
  )
}
