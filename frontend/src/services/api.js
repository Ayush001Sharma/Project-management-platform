import axios from 'axios'

import { tokenStorage } from '../utils/tokenStorage'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api'

/** Shared Axios instance for every backend call. */
export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 15000,
})

// A 401 from these endpoints is a normal outcome (bad credentials, or logging out
// with an already-expired token), not an expired session.
const AUTH_ENDPOINTS_WITHOUT_SESSION_HANDLING = ['/auth/login', '/auth/register', '/auth/logout']

let unauthorizedHandler = null

/**
 * Register the function called when an authenticated request gets a 401
 * (the AuthProvider clears state and navigates to /login via React Router).
 * Returns an unregister function.
 */
export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler
  return () => {
    if (unauthorizedHandler === handler) unauthorizedHandler = null
  }
}

function isExcluded(url = '') {
  return AUTH_ENDPOINTS_WITHOUT_SESSION_HANDLING.some((path) => url.endsWith(path))
}

api.interceptors.request.use((config) => {
  const token = tokenStorage.get()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status
    // Only react while we still hold a token: the handler clears it, so a burst of
    // parallel 401s triggers a single redirect instead of a loop.
    if (status === 401 && !isExcluded(error.config?.url) && tokenStorage.get()) {
      tokenStorage.clear()
      unauthorizedHandler?.()
    }
    return Promise.reject(error)
  },
)

/** Unwrap the success envelope {success, message, data} and return `data`. */
export function unwrap(response) {
  return response.data?.data
}
