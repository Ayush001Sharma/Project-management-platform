import { Button, Input, Select } from '../ui'
import { ORDER_OPTIONS, PRIORITY_OPTIONS, SORT_OPTIONS, STATUS_OPTIONS } from '../../utils/taskOptions'

/**
 * Search box, status and priority filters, and (optionally) sort controls.
 * @param {string} search current text in the search box (not debounced)
 * @param {string} status '' means All
 * @param {string} priority '' means All
 * @param {boolean} [withSort] show "Sort by" and "Order"
 * @param {string} [sortBy]
 * @param {string} [order]
 * @param {(field: string, value: string) => void} onChange
 * @param {() => void} onClear
 * @param {boolean} hasFilters shows the Clear filters button
 */
export default function TaskFilters({
  search,
  status,
  priority,
  withSort = false,
  sortBy,
  order,
  onChange,
  onClear,
  hasFilters,
}) {
  return (
    <div role="search" aria-label="Filter tasks" className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)]">
        <div className="sm:col-span-2 lg:col-span-1">
          <Input
            label="Search tasks"
            type="search"
            name="search"
            placeholder="Title or description"
            value={search}
            onChange={(event) => onChange('search', event.target.value)}
          />
        </div>
        <Select
          label="Status"
          name="status"
          placeholder="All statuses"
          options={STATUS_OPTIONS}
          value={status}
          onChange={(event) => onChange('status', event.target.value)}
        />
        <Select
          label="Priority"
          name="priority"
          placeholder="All priorities"
          options={PRIORITY_OPTIONS}
          value={priority}
          onChange={(event) => onChange('priority', event.target.value)}
        />
      </div>
      {withSort || hasFilters ? (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          {withSort ? (
            <>
              <Select
                label="Sort by"
                name="sort_by"
                options={SORT_OPTIONS}
                value={sortBy}
                onChange={(event) => onChange('sort_by', event.target.value)}
              />
              <Select
                label="Order"
                name="order"
                options={ORDER_OPTIONS}
                value={order}
                onChange={(event) => onChange('order', event.target.value)}
              />
            </>
          ) : null}
          {hasFilters ? (
            <Button variant="ghost" onClick={onClear} className="sm:ml-auto">
              Clear filters
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}
