import { useCallback, useEffect, useMemo, useState } from 'react'

import { setUnauthorizedHandler } from '../services/api'
import * as authService from '../services/authService'
import { tokenStorage } from '../utils/tokenStorage'
import { AuthContext } from './authContextObject'
import { SESSION_END } from './sessionEnd'

/**
 * Holds the signed-in user and the access token.
 *
 * The token is kept in localStorage (see utils/tokenStorage.js for the
 * trade-off versus an HttpOnly cookie). On start-up an existing token is checked
 * with GET /auth/me and discarded if it is no longer valid.
 *
 * It never navigates itself. It records why a session ended (`sessionEnd`) and
 * ProtectedRoute performs the single redirect to /login with the right message.
 * React Router applies navigations as transitions, so an extra imperative
 * navigate() here would race the route guard's redirect and lose the message.
 */
export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => tokenStorage.get())
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(() => Boolean(tokenStorage.get()))
  const [sessionEnd, setSessionEnd] = useState(null)

  const clearSession = useCallback((reason) => {
    tokenStorage.clear()
    setToken(null)
    setUser(null)
    setSessionEnd(reason)
  }, [])

  // Initial session check.
  useEffect(() => {
    if (!tokenStorage.get()) return undefined
    let cancelled = false
    authService
      .me()
      .then((currentUser) => {
        if (!cancelled) setUser(currentUser)
      })
      .catch(() => {
        if (!cancelled) clearSession(SESSION_END.EXPIRED)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [clearSession])

  // A 401 on any authenticated request ends the session; ProtectedRoute then
  // redirects to /login with the "session expired" message and the current location.
  useEffect(
    () =>
      setUnauthorizedHandler(() => {
        clearSession(SESSION_END.EXPIRED)
        setLoading(false)
      }),
    [clearSession],
  )

  const login = useCallback(async ({ email, password }) => {
    const data = await authService.login({ email, password })
    tokenStorage.set(data.access_token)
    setToken(data.access_token)
    setUser(data.user)
    setSessionEnd(null)
    return data.user
  }, [])

  const register = useCallback((values) => authService.register(values), [])

  /** Tell the server (best effort), then always forget the token locally. */
  const logout = useCallback(async () => {
    try {
      await authService.logout()
    } catch {
      // The token may already be expired; logging out locally is what matters.
    } finally {
      clearSession(SESSION_END.SIGNED_OUT)
    }
  }, [clearSession])

  const value = useMemo(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(user && token),
      loading,
      sessionEnd,
      login,
      register,
      logout,
    }),
    [user, token, loading, sessionEnd, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
