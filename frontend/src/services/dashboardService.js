import { api, unwrap } from './api'

/**
 * GET /dashboard/stats -> {total_projects, active_projects, total_tasks, completed_tasks,
 * pending_tasks, recent_projects: ProjectListItem[], recent_tasks: Task[]}
 */
export async function getStats({ signal } = {}) {
  return unwrap(await api.get('/dashboard/stats', { signal }))
}
