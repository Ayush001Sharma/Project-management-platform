import { MEMBER, OWNER } from './renderPage'

export function makeProjectDetail(overrides = {}) {
  return {
    id: 'p1',
    name: 'Website Redesign',
    description: 'Refresh the marketing site',
    owner: { id: OWNER.id, name: OWNER.name },
    created_at: '2026-11-10T09:00:00Z',
    updated_at: '2026-11-10T09:00:00Z',
    members: [
      { id: OWNER.id, name: OWNER.name, email: OWNER.email, joined_at: '2026-11-10T09:00:00Z', is_owner: true },
      { id: MEMBER.id, name: MEMBER.name, email: MEMBER.email, joined_at: '2026-11-11T09:00:00Z', is_owner: false },
    ],
    task_summary: { total: 3, by_status: { Todo: 1, 'In Progress': 1, Completed: 1 } },
    ...overrides,
  }
}

export function makeTask(overrides = {}) {
  return {
    id: 't1',
    title: 'Write copy',
    description: 'Homepage copy',
    status: 'Todo',
    priority: 'Medium',
    due_date: null,
    created_at: '2026-11-12T09:00:00Z',
    updated_at: '2026-11-12T09:00:00Z',
    project: { id: 'p1', name: 'Website Redesign' },
    creator: { id: OWNER.id, name: OWNER.name },
    assignee: { id: MEMBER.id, name: MEMBER.name },
    ...overrides,
  }
}

export function taskPage(items, { page = 1, limit = 10, total = items.length } = {}) {
  return { items, page, limit, total, total_pages: Math.ceil(total / limit) }
}
