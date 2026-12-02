import { api, unwrap } from './api'

/** GET /projects -> ProjectListItem[] ({id, name, description, owner, member_count, task_count, ...}). */
export async function listProjects({ signal } = {}) {
  return unwrap(await api.get('/projects', { signal }))
}

/** GET /projects/:id -> ProjectDetail ({..., owner, members[], task_summary: {total, by_status}}). */
export async function getProject(projectId, { signal } = {}) {
  return unwrap(await api.get(`/projects/${projectId}`, { signal }))
}

/** POST /projects {name, description} -> Project. */
export async function createProject({ name, description }) {
  return unwrap(await api.post('/projects', { name, description }))
}

/** PUT /projects/:id {name, description} -> Project (full replacement). */
export async function updateProject(projectId, { name, description }) {
  return unwrap(await api.put(`/projects/${projectId}`, { name, description }))
}

/** DELETE /projects/:id (members and tasks are deleted with it). */
export async function deleteProject(projectId) {
  await api.delete(`/projects/${projectId}`)
}

/** GET /projects/:id/members -> Member[] ({id, name, email, joined_at, is_owner}). */
export async function listMembers(projectId, { signal } = {}) {
  return unwrap(await api.get(`/projects/${projectId}/members`, { signal }))
}

/** POST /projects/:id/members with exactly one of {email} or {user_id} -> Member. */
export async function addMember(projectId, { email, userId }) {
  const body = email ? { email } : { user_id: userId }
  return unwrap(await api.post(`/projects/${projectId}/members`, body))
}

/** DELETE /projects/:id/members/:userId (their tasks in the project become unassigned). */
export async function removeMember(projectId, userId) {
  await api.delete(`/projects/${projectId}/members/${userId}`)
}
