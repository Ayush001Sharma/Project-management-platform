import { AlertIcon, CheckCircleIcon, InfoIcon } from './icons'

const STYLES = {
  success: { box: 'border-green-200 bg-green-50 text-green-800', Icon: CheckCircleIcon },
  error: { box: 'border-red-200 bg-red-50 text-red-800', Icon: AlertIcon },
  info: { box: 'border-blue-200 bg-blue-50 text-blue-800', Icon: InfoIcon },
}

/**
 * Inline message box.
 * @param {'success'|'error'|'info'} [variant='info']
 * @param {string} [title]
 * Errors use role="alert" (announced immediately); others use role="status".
 */
export default function Alert({ variant = 'info', title, children, className = '' }) {
  const { box, Icon } = STYLES[variant] || STYLES.info
  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={`flex gap-3 rounded-md border p-3 text-sm ${box} ${className}`}
    >
      <Icon className="mt-0.5 h-5 w-5 shrink-0" />
      <div>
        {title ? <p className="font-medium">{title}</p> : null}
        {children ? <div>{children}</div> : null}
      </div>
    </div>
  )
}
