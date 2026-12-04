import { Button, EmptyState, ErrorState, Pagination, Spinner } from '../ui'
import { CheckSquareIcon } from '../ui/icons'
import { useApiResource } from '../../hooks/useApiResource'
import TaskFilters from './TaskFilters'
import TaskList from './TaskList'

/**
 * Shared task list: URL-synced filters (debounced search), optional sorting,
 * loading/error/empty states, the list itself and pagination. Used by the
 * project page and My Tasks.
 *
 * @param {ReturnType<typeof import('../../hooks/useTaskListQuery').useTaskListQuery>} query
 *   URL-synced list state, owned by the page (so the page can add params such as `scope`
 *   through the same instance)
 * @param {(params, {signal}) => Promise<TaskPage>} fetchPage loads one page
 * @param {Array<string|number|boolean>} deps extra values that should trigger a refetch
 * @param {boolean} [showProject] show the project name on each row
 * @param {boolean} [withSort] show sort controls (create the query with {withSort: true})
 * @param {{title: string, message: string, action?: React.ReactNode}} emptyState
 *   shown when there are no tasks at all (no filters applied)
 */
export default function TaskListPanel({ query, fetchPage, deps = [], showProject = false, withSort = false, emptyState }) {
  const { apiParams, hasFilters } = query
  const { data, error, loading, reload } = useApiResource(
    ({ signal }) => fetchPage(apiParams, { signal }),
    [...deps, JSON.stringify(apiParams)],
  )

  let body
  if (loading && !data) {
    body = (
      <div className="flex justify-center py-10 text-indigo-600">
        <Spinner className="h-6 w-6" label="Loading tasks…" />
      </div>
    )
  } else if (error) {
    body = <ErrorState message={error.message} onRetry={reload} />
  } else if (data && data.total === 0 && !hasFilters) {
    body = <EmptyState icon={CheckSquareIcon} {...emptyState} />
  } else if (data && data.total === 0) {
    body = (
      <EmptyState
        icon={CheckSquareIcon}
        title="No tasks match your filters"
        message="Try a different search, or clear the filters to see every task."
        action={
          <Button variant="secondary" onClick={query.clearFilters}>
            Clear filters
          </Button>
        }
      />
    )
  } else if (data && data.items.length === 0) {
    body = (
      <EmptyState
        title="Nothing on this page"
        message={`There are only ${data.total_pages} ${data.total_pages === 1 ? 'page' : 'pages'}.`}
        action={
          <Button variant="secondary" onClick={() => query.setPage(1)}>
            Go to the first page
          </Button>
        }
      />
    )
  } else if (data) {
    body = (
      <div className={loading ? 'opacity-60 transition-opacity' : ''} aria-busy={loading || undefined}>
        <TaskList tasks={data.items} showProject={showProject} />
        <div className="mt-4 border-t border-gray-100 pt-4">
          <Pagination
            page={data.page}
            totalPages={data.total_pages}
            total={data.total}
            limit={data.limit}
            onPageChange={query.setPage}
          />
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <TaskFilters
        search={query.searchInput}
        status={query.status}
        priority={query.priority}
        withSort={withSort}
        sortBy={query.sortBy}
        order={query.order}
        hasFilters={hasFilters || Boolean(query.searchInput)}
        onChange={query.setFilter}
        onClear={query.clearFilters}
      />
      <p className="text-sm text-gray-600" aria-live="polite">
        {data && !error ? `${data.total} ${data.total === 1 ? 'task' : 'tasks'}${hasFilters ? ' match' : ''}` : ' '}
      </p>
      {body}
    </div>
  )
}
