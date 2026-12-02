/**
 * Whether to SHOW owner-only controls. A usability hint only: the backend decides
 * every action (PBAC), and the UI still handles a 403 if this is ever wrong.
 */
export function isProjectOwner(project, user) {
  return Boolean(project?.owner?.id && user?.id && project.owner.id === user.id)
}
