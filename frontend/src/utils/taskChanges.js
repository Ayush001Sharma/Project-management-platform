import { localInputToUtcIso, utcIsoToLocalInput } from './dates'

/** Form values -> API values (null clears a nullable field). */
const toApi = {
  title: (value) => value.trim(),
  description: (value) => value.trim() || null,
  assignee_id: (value) => value || null,
  priority: (value) => value,
  due_date: (value) => localInputToUtcIso(value),
}

export function initialTaskValues(task) {
  return {
    title: task.title,
    description: task.description ?? '',
    assignee_id: task.assignee?.id ?? '',
    priority: task.priority,
    due_date: utcIsoToLocalInput(task.due_date),
  }
}

/** Only the fields whose API value differs from the task's current value. */
export function changedFields(task, values) {
  const before = initialTaskValues(task)
  const changes = {}
  for (const [field, convert] of Object.entries(toApi)) {
    const next = convert(values[field])
    if (next !== convert(before[field])) changes[field] = next
  }
  return changes
}
