/** Option lists for task selects; values are the exact API values. */
export const TASK_STATUSES = ['Todo', 'In Progress', 'Completed']
export const TASK_PRIORITIES = ['Low', 'Medium', 'High']
export const STATUS_OPTIONS = TASK_STATUSES.map((value) => ({ value, label: value }))
export const PRIORITY_OPTIONS = TASK_PRIORITIES.map((value) => ({ value, label: value }))
export const SORT_OPTIONS = [
  { value: 'created_at', label: 'Created date' },
  { value: 'due_date', label: 'Due date' },
  { value: 'priority', label: 'Priority' },
]
export const ORDER_OPTIONS = [
  { value: 'desc', label: 'Descending' },
  { value: 'asc', label: 'Ascending' },
]
