import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { makeTask } from '../../test/fixtures'
import TaskList from './TaskList'

function mockViewport(isDesktop) {
  vi.stubGlobal('matchMedia', (query) => ({
    matches: isDesktop,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
  }))
}

const tasks = [
  makeTask(),
  makeTask({ id: 't2', title: 'Fix footer', assignee: null, project: { id: 'p2', name: 'Docs' } }),
]

function renderList(props) {
  return render(
    <MemoryRouter>
      <TaskList tasks={tasks} {...props} />
    </MemoryRouter>,
  )
}

describe('TaskList', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('renders a real table with column headers on desktop', () => {
    mockViewport(true)
    renderList({ showProject: true })
    const table = screen.getByRole('table')
    const headers = within(table).getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers).toEqual(['Title', 'Status', 'Priority', 'Assignee', 'Due', 'Updated'])
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(2)
    expect(within(rows[0]).getByRole('rowheader')).toHaveTextContent('Write copy')
    expect(within(rows[0]).getByRole('link', { name: 'Write copy' })).toHaveAttribute('href', '/tasks/t1')
    expect(within(rows[1]).getByText('Unassigned')).toBeInTheDocument()
    expect(within(rows[1]).getByText('Docs')).toBeInTheDocument()
  })

  it('renders cards (and no table) on small screens', () => {
    mockViewport(false)
    renderList()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    const cards = screen.getAllByRole('listitem')
    expect(cards).toHaveLength(2)
    expect(within(cards[0]).getByRole('link')).toHaveAttribute('href', '/tasks/t1')
    expect(within(cards[0]).getByText('Assignee:')).toBeInTheDocument()
    expect(screen.queryByText('Docs')).not.toBeInTheDocument() // project hidden unless showProject
  })
})
