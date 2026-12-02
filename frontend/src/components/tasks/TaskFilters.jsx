import { Button, Input, Select } from '../ui'
import { PRIORITY_OPTIONS, STATUS_OPTIONS } from '../../utils/taskOptions'

/**
 * Search box plus status and priority filters.
 * @param {string} search current text in the search box (not debounced)
 * @param {string} status '' means All
 * @param {string} priority '' means All
 * @param {(field: 'search'|'status'|'priority', value: string) => void} onChange
 * @param {() => void} onClear
 * @param {boolean} hasFilters shows the Clear filters button
 */
export default function TaskFilters({ search, status, priority, onChange, onClear, hasFilters }) {
  return (
    <div
      role="search"
      aria-label="Filter tasks"
      className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)_auto] lg:items-end"
    >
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
      {hasFilters ? (
        <Button variant="ghost" onClick={onClear} className="sm:col-span-2 lg:col-span-1">
          Clear filters
        </Button>
      ) : null}
    </div>
  )
}
