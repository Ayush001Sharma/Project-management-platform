import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

import App from '../App'
import { AuthProvider } from '../context/AuthProvider'
import { ToastProvider } from '../context/ToastProvider'

/** Render the whole app (real routes and providers) at `initialEntry`. */
export function renderApp(initialEntry = '/') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <ToastProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>,
  )
}

/** Build an error shaped like the ones Axios rejects with. */
export function axiosError(status, data) {
  const error = new Error(`Request failed with status code ${status}`)
  error.isAxiosError = true
  error.response = { status, data, headers: {} }
  return error
}
