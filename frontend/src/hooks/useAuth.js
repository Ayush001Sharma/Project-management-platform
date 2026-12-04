import { useContext } from 'react'

import { AuthContext } from '../context/authContextObject'

/** {user, token, isAuthenticated, loading, sessionEnd, login, register, logout}. Use inside <AuthProvider>. */
export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>')
  return context
}
