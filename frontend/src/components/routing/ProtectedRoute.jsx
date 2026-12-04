import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { loginRedirectState } from '../../context/sessionEnd'
import { useAuth } from '../../hooks/useAuth'
import { PageLoader } from '../ui/Spinner'

/**
 * Renders child routes only for signed-in users; otherwise redirects to /login,
 * remembering the requested location so login can send the user back.
 *
 * NOTE: this is UX only. The backend authenticates and authorizes every request;
 * hiding a route here protects nothing by itself.
 */
export default function ProtectedRoute() {
  const { isAuthenticated, loading, sessionEnd } = useAuth()
  const location = useLocation()

  if (loading) return <PageLoader label="Checking your session…" />
  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={loginRedirectState(sessionEnd, location)} />
  }
  return <Outlet />
}
