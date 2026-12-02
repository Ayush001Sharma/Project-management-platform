import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'

import Modal from './Modal'

function Harness() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        Open dialog
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title="Example">
        <input aria-label="First field" />
        <button type="button">Last button</button>
      </Modal>
    </>
  )
}

describe('Modal', () => {
  it('moves focus in, traps Tab, locks scroll, closes on Esc and returns focus to the trigger', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    const trigger = screen.getByRole('button', { name: 'Open dialog' })
    await user.click(trigger)

    const dialog = screen.getByRole('dialog', { name: 'Example' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    expect(document.body.style.overflow).toBe('hidden')
    // First focusable element (the close button) receives focus.
    expect(screen.getByRole('button', { name: 'Close dialog' })).toHaveFocus()

    await user.tab()
    expect(screen.getByLabelText('First field')).toHaveFocus()
    await user.tab()
    expect(screen.getByRole('button', { name: 'Last button' })).toHaveFocus()
    await user.tab() // wraps around inside the dialog
    expect(screen.getByRole('button', { name: 'Close dialog' })).toHaveFocus()
    await user.tab({ shift: true })
    expect(screen.getByRole('button', { name: 'Last button' })).toHaveFocus()

    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(document.body.style.overflow).toBe('')
    expect(trigger).toHaveFocus()
  })

  it('closes when the backdrop is clicked', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open dialog' }))
    await user.click(document.querySelector('[aria-hidden="true"].absolute.inset-0'))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})
