import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { Button, Card, EmptyState, ErrorState, Pagination, Spinner } from '../ui'
import { CheckSquareIcon } from '../ui/icons'
import { useApiResource } from '../../hooks/useApiResource'
import { useDebouncedValue } from '../../hooks/useDebouncedValue'
import * as taskService from '../../services/taskService'
import TaskFilters from './TaskFilters'
import TaskFormModal from './TaskFormModal'
import TaskList from './TaskList'

export const PAGE_SIZE = 10
export const SEARCH_DEBOUNCE_MS = 400

function readPage(value) {
  const page = Number.parseInt(value ?? '1', 10)
  return Number.isFinite(page) && page > 0 ? page : 1
}

/**
 * The project's task list. Filters and the page live in the URL query string
 * (?search=&status=&priority=&page=) so refresh and Back restore them.
 * @param {object} project ProjectDetail
 * @param {number} refreshKey changing it refetches (e.g. after member changes)
 * @param {() => void} onTaskCreated lets the page refresh its summary
 */
export default function ProjectTasksSection({ project, refreshKey, onTaskCreated }) {
  const [searchParams, setSearchParams] = useSearchParams()
  const urlSearch = searchParams.get('search') ?? ''
  const status = searchParams.get('status') ?? ''
  const priority = searchParams.get('priority') ?? ''
  const page = readPage(searchParams.get('page'))
  const hasFilters = Boolean(urlSearch || status || priority)
  const [createOpen, setCreateOpen] = useState(false)

  /** Update query params; any change other than `page` goes back to page 1. */
  function updateParams(changes, { replace = false } = {}) {
    setSearchParams(
      (current) => {
        const next = new URLSearchParams(current)
        for (const [key, value] of Object.entries(changes)) {
          if (value) next.set(key, String(value))
          else next.delete(key)
        }
        if (!('page' in changes) || changes.page === 1) next.delete('page')
        return next
      },
      { replace },
    )
  }

  // Search box: typed text is debounced before it reaches the URL (and the API).
  const [searchInput, setSearchInput] = useState(urlSearch)
  const debouncedSearch = useDebouncedValue(searchInput, SEARCH_DEBOUNCE_MS)

  // When the URL changes from outside (Back button, Clear filters), mirror it in the box.
  const [syncedUrlSearch, setSyncedUrlSearch] = useState(urlSearch)
  if (urlSearch !== syncedUrlSearch) {
    setSyncedUrlSearch(urlSearch)
    if (urlSearch !== searchInput.trim()) setSearchInput(urlSearch)
  }

  // Push the debounced text to the URL. This must run only when the debounced text
  // changes (not when the URL does, or Back would be undone), so it reads the
  // current URL value and updater through a ref.
  const latest = useRef({ urlSearch, updateParams })
  useEffect(() => {
    latest.current = { urlSearch, updateParams }
  })
  useEffect(() => {
    const term = debouncedSearch.trim()
    if (term !== latest.current.urlSearch) latest.current.updateParams({ search: term }, { replace: true })
  }, [debouncedSearch])

  const { data, error, loading, reload } = useApiResource(
    ({ signal }) =>
      taskService.listProjectTasks(
        project.id,
        { search: urlSearch, status, priority, page, limit: PAGE_SIZE },
        { signal },
      ),
    [project.id, urlSearch, status, priority, page, refreshKey],
  )

  function handleFilterChange(field, value) {
    if (field === 'search') setSearchInput(value)
    else updateParams({ [field]: value })
  }

  function clearFilters() {
    setSearchInput('')
    updateParams({ search: '', status: '', priority: '' })
  }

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
    body = (
      <EmptyState
        icon={CheckSquareIcon}
        title="No tasks yet"
        message="Create the first task for this project."
        action={<Button onClick={() => setCreateOpen(true)}>New task</Button>}
      />
    )
  } else if (data && data.total === 0) {
    body = (
      <EmptyState
        icon={CheckSquareIcon}
        title="No tasks match your filters"
        message="Try a different search, or clear the filters to see every task."
        action={
          <Button variant="secondary" onClick={clearFilters}>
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
          <Button variant="secondary" onClick={() => updateParams({ page: 1 })}>
            Go to the first page
          </Button>
        }
      />
    )
  } else if (data) {
    body = (
      <div className={loading ? 'opacity-60 transition-opacity' : ''} aria-busy={loading || undefined}>
        <TaskList tasks={data.items} />
        <div className="mt-4 border-t border-gray-100 pt-4">
          <Pagination
            page={data.page}
            totalPages={data.total_pages}
            total={data.total}
            limit={data.limit}
            onPageChange={(next) => updateParams({ page: next })}
          />
        </div>
      </div>
    )
  }

  return (
    <Card
      as="section"
      title="Tasks"
      actions={
        <Button size="sm" onClick={() => setCreateOpen(true)}>
          New task
        </Button>
      }
    >
      <div className="space-y-4">
        <TaskFilters
          search={searchInput}
          status={status}
          priority={priority}
          hasFilters={hasFilters || Boolean(searchInput)}
          onChange={handleFilterChange}
          onClear={clearFilters}
        />
        <p className="text-sm text-gray-600" aria-live="polite">
          {data && !error ? `${data.total} ${data.total === 1 ? 'task' : 'tasks'}${hasFilters ? ' match' : ''}` : ' '}
        </p>
        {body}
      </div>

      <TaskFormModal
        open={createOpen}
        project={project}
        onClose={() => setCreateOpen(false)}
        onCreated={() => {
          setCreateOpen(false)
          reload()
          onTaskCreated?.()
        }}
      />
    </Card>
  )
}
