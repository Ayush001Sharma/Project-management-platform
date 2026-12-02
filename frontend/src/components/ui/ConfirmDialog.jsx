import Alert from './Alert'
import Button from './Button'
import Modal from './Modal'

/**
 * Confirmation modal for destructive actions.
 * @param {boolean} open
 * @param {string} title
 * @param {React.ReactNode} children explanation of what will happen
 * @param {string} confirmLabel e.g. "Delete project"
 * @param {() => void} onConfirm
 * @param {() => void} onCancel
 * @param {boolean} [busy] disables both buttons and shows a spinner on confirm
 * @param {string} [error] shown above the buttons (e.g. a 403 from the server)
 */
export default function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel = 'Confirm',
  onConfirm,
  onCancel,
  busy = false,
  error,
}) {
  return (
    <Modal
      open={open}
      onClose={busy ? () => {} : onCancel}
      title={title}
      footer={
        <>
          <Button variant="secondary" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm} loading={busy}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="space-y-3 text-sm text-gray-700">
        {error ? <Alert variant="error">{error}</Alert> : null}
        {children}
      </div>
    </Modal>
  )
}
