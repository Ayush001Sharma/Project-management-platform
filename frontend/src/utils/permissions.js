/**
 * Whether to SHOW owner-only controls. A usability hint only: the backend decides
 * every action (PBAC), and the UI still handles a 403 if this is ever wrong.
 */
export function isProjectOwner(project, user) {
  return Boolean(project?.owner?.id && user?.id && project.owner.id === user.id)
}

/** Whether to ENABLE task editing controls: the task's creator or assignee (task:update). A hint only. */
export function canEditTask(task, user) {
  if (!task || !user?.id) return false
  return task.creator?.id === user.id || task.assignee?.id === user.id
}

/** Whether to SHOW Delete: project owner AND task still in Todo (task:delete). A hint only. */
export function canDeleteTask(task, project, user) {
  return isProjectOwner(project, user) && task?.status === 'Todo'
}
