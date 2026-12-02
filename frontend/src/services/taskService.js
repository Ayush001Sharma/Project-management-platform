import { api, unwrap } from './api'
import { cleanParams } from './params'

/**
 * Query params accepted by the list endpoints: search, status, priority,
 * assigned_to_me, assignee_id, sort_by, order, page, limit.
 * Both return a page: {items: Task[], page, limit, total, total_pages}.
 */

/** GET /tasks (all tasks in the user's projects). */
export async function listTasks(params = {}, { signal } = {}) {
  return unwrap(await api.get('/tasks', { params: cleanParams(params), signal }))
}

/** GET /projects/:id/tasks. */
export async function listProjectTasks(projectId, params = {}, { signal } = {}) {
  return unwrap(await api.get(`/projects/${projectId}/tasks`, { params: cleanParams(params), signal }))
}

/** POST /projects/:id/tasks {title, description, assignee_id, priority, due_date} -> Task. */
export async function createTask(projectId, payload) {
  return unwrap(await api.post(`/projects/${projectId}/tasks`, payload))
}
