import { createContext } from 'react'

/**
 * Value: {user, token, isAuthenticated, loading, sessionEnd, login, register, logout}.
 * Provided by <AuthProvider>; read it with useAuth().
 */
export const AuthContext = createContext(null)
