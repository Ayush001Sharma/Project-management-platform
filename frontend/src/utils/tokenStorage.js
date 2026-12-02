/*
 * Access-token storage.
 *
 * Trade-off: the token lives in localStorage. Any script running on the page
 * (e.g. via an XSS bug) could read it, which an HttpOnly cookie would prevent.
 * We accept this for simplicity (no CSRF handling, works across origins with a
 * plain Authorization header) and mitigate it with short-lived tokens (see
 * ACCESS_TOKEN_EXPIRE_MINUTES on the backend) and React's default escaping.
 *
 * Storage can throw (private mode, blocked site data), so every access is guarded.
 */

const TOKEN_KEY = 'pmp.accessToken'

export const tokenStorage = {
  get() {
    try {
      return window.localStorage.getItem(TOKEN_KEY)
    } catch {
      return null
    }
  },
  set(token) {
    try {
      window.localStorage.setItem(TOKEN_KEY, token)
    } catch {
      // Ignore: the session simply won't survive a reload.
    }
  },
  clear() {
    try {
      window.localStorage.removeItem(TOKEN_KEY)
    } catch {
      // Ignore.
    }
  },
}
