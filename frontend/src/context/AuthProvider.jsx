import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { setUnauthorizedHandler } from '../services/api'
import * as authService from '../services/authService'
import { SESSION_EXPIRED } from '../utils/messages'
import { tokenStorage } from '../utils/tokenStorage'
import { AuthContext } from './authContextObject'

/**
 * Holds the signed-in user and the access token.
 *
 * The token is kept in localStorage (see utils/tokenStorage.js for the
 * trade-off versus an HttpOnly cookie). On start-up an existing token is checked
 * with GET /auth/me and discarded if it is no longer valid.
 *
 * Must be rendered inside the router: an expired session navigates to /login.
 */
export function AuthProvider({ children }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [token, setToken] = useState(() => tokenStorage.get())
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(() => Boolean(tokenStorage.get()))

  const clearSession = useCallback(() => {
    tokenStorage.clear()
    setToken(null)
    setUser(null)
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
        if (!cancelled) clearSession()
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [clearSession])

  // Expired/invalid session on any authenticated request -> back to /login,
  // remembering where the user was. Uses router navigation, not a page reload.
  const locationRef = useRef(location)
  useEffect(() => {
    locationRef.current = location
  }, [location])

  useEffect(
    () =>
      setUnauthorizedHandler(() => {
        clearSession()
        setLoading(false)
        navigate('/login', { replace: true, state: { ...SESSION_EXPIRED, from: locationRef.current } })
      }),
    [navigate, clearSession],
  )

  const login = useCallback(async ({ email, password }) => {
    const data = await authService.login({ email, password })
    tokenStorage.set(data.access_token)
    setToken(data.access_token)
    setUser(data.user)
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
      clearSession()
    }
  }, [clearSession])

  const value = useMemo(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(user && token),
      loading,
      login,
      register,
      logout,
    }),
    [user, token, loading, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
