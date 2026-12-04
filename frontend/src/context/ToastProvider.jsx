import { useCallback, useMemo, useRef, useState } from 'react'

import { AlertIcon, CheckCircleIcon, CloseIcon, InfoIcon } from '../components/ui/icons'
import { ToastContext } from './toastContextObject'

const DURATION_MS = 4000
const STYLES = {
  success: { box: 'border-green-200', Icon: CheckCircleIcon, icon: 'text-green-600' },
  error: { box: 'border-red-200', Icon: AlertIcon, icon: 'text-red-600' },
  info: { box: 'border-blue-200', Icon: InfoIcon, icon: 'text-blue-600' },
}

/**
 * Provides useToast(): toast.success(msg), toast.error(msg), toast.info(msg).
 * Toasts are announced through a polite live region and auto-dismiss.
 */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const nextId = useRef(1)

  const dismiss = useCallback((id) => {
    setToasts((current) => current.filter((t) => t.id !== id))
  }, [])

  const show = useCallback(
    (variant, message) => {
      const id = nextId.current++
      setToasts((current) => [...current, { id, variant, message }])
      setTimeout(() => dismiss(id), DURATION_MS)
      return id
    },
    [dismiss],
  )

  const api = useMemo(
    () => ({
      success: (message) => show('success', message),
      error: (message) => show('error', message),
      info: (message) => show('info', message),
      dismiss,
    }),
    [show, dismiss],
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        aria-live="polite"
        role="status"
        className="pointer-events-none fixed inset-x-0 bottom-0 z-[60] flex flex-col items-center gap-2 p-4 sm:items-end"
      >
        {toasts.map(({ id, variant, message }) => {
          const { box, Icon, icon } = STYLES[variant] || STYLES.info
          return (
            <div
              key={id}
              className={`pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg border bg-white p-3 text-sm text-gray-800 shadow-lg ${box}`}
            >
              <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${icon}`} />
              <p className="flex-1">{message}</p>
              <button
                type="button"
                onClick={() => dismiss(id)}
                className="-m-1.5 rounded p-2.5 text-gray-500 hover:text-gray-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                aria-label="Dismiss notification"
              >
                <CloseIcon className="h-4 w-4" />
              </button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}
