import { createContext } from 'react'

/** Value: {success, error, info, dismiss}. Provided by <ToastProvider>. */
export const ToastContext = createContext(null)
