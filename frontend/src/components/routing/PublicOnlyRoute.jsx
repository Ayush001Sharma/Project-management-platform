import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { useAuth } from '../../hooks/useAuth'
import { PageLoader } from '../ui/Spinner'

/** For /login and /register: signed-in users are sent on (to where they were going, or /dashboard). */
export default function PublicOnlyRoute() {
  const { isAuthenticated, loading } = useAuth()
  const location = useLocation()

  if (loading) return <PageLoader label="Checking your session…" />
  if (isAuthenticated) {
    const from = location.state?.from
    const target = from ? `${from.pathname}${from.search || ''}${from.hash || ''}` : '/dashboard'
    return <Navigate to={target} replace />
  }
  return <Outlet />
}
