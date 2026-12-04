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

/** GET /tasks/:id -> Task ({..., project: {id, name}, creator, assignee}). */
export async function getTask(taskId, { signal } = {}) {
  return unwrap(await api.get(`/tasks/${taskId}`, { signal }))
}

/**
 * PATCH /tasks/:id with only the fields to change -> Task. Absent fields are kept;
 * null clears description, assignee_id or due_date. Completing a task that lacks an
 * assignee, title or description fails with 422 listing every unmet condition.
 */
export async function updateTask(taskId, changes) {
  return unwrap(await api.patch(`/tasks/${taskId}`, changes))
}

/** DELETE /tasks/:id (only the project owner, only tasks in Todo). */
export async function deleteTask(taskId) {
  await api.delete(`/tasks/${taskId}`)
}
