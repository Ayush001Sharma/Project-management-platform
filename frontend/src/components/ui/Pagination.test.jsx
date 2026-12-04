import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { pageItems } from '../../utils/pagination'
import Pagination from './Pagination'

describe('pageItems', () => {
  it('lists every page when there are few', () => {
    expect(pageItems(1, 5)).toEqual([1, 2, 3, 4, 5])
  })
  it('collapses long ranges with gaps around the current page', () => {
    expect(pageItems(5, 10)).toEqual([1, '…', 4, 5, 6, '…', 10])
    expect(pageItems(1, 10)).toEqual([1, 2, '…', 10])
    expect(pageItems(10, 10)).toEqual([1, '…', 9, 10])
  })
})

describe('Pagination', () => {
  it('shows the range and moves between pages', async () => {
    const onPageChange = vi.fn()
    const user = userEvent.setup()
    render(<Pagination page={2} totalPages={3} total={25} limit={10} onPageChange={onPageChange} />)
    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 11–20 of 25')
    expect(screen.getByRole('button', { name: 'Page 2' })).toHaveAttribute('aria-current', 'page')
    await user.click(screen.getByRole('button', { name: 'Next page' }))
    await user.click(screen.getByRole('button', { name: 'Previous page' }))
    await user.click(screen.getByRole('button', { name: 'Page 3' }))
    expect(onPageChange.mock.calls).toEqual([[3], [1], [3]])
  })

  it('disables prev on the first page and next on the last', () => {
    render(<Pagination page={1} totalPages={1} total={4} limit={10} onPageChange={() => {}} />)
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled()
  })

  it('renders nothing when there are no items', () => {
    const { container } = render(<Pagination page={1} totalPages={0} total={0} limit={10} onPageChange={() => {}} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('hides page numbers on small screens without a competing display class', () => {
    // Regression: `inline-flex` alongside `hidden` kept the numbers visible on phones.
    render(<Pagination page={1} totalPages={2} total={14} limit={10} onPageChange={() => {}} />)
    const classes = screen.getByRole('button', { name: 'Page 2' }).className.split(/\s+/)
    expect(classes).toContain('hidden')
    expect(classes).toContain('sm:inline-flex')
    expect(classes).not.toContain('inline-flex')
  })
})
