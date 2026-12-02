/** Option lists for task selects; values are the exact API values. */
export const TASK_STATUSES = ['Todo', 'In Progress', 'Completed']
export const TASK_PRIORITIES = ['Low', 'Medium', 'High']
export const STATUS_OPTIONS = TASK_STATUSES.map((value) => ({ value, label: value }))
export const PRIORITY_OPTIONS = TASK_PRIORITIES.map((value) => ({ value, label: value }))
