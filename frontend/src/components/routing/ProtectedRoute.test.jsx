import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { AuthContext } from '../../context/authContextObject'
import ProtectedRoute from './ProtectedRoute'

function LoginProbe() {
  const location = useLocation()
  return <p>Login page (from {location.state?.from?.pathname})</p>
}

function renderAt(path, auth) {
  return render(
    <AuthContext.Provider value={{ user: null, token: null, ...auth }}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/login" element={<LoginProbe />} />
          <Route element={<ProtectedRoute />}>
            <Route path="/projects/:id" element={<p>Secret project content</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe('ProtectedRoute', () => {
  it('redirects unauthenticated users to /login and remembers where they were going', () => {
    renderAt('/projects/42', { isAuthenticated: false, loading: false })
    expect(screen.getByText('Login page (from /projects/42)')).toBeInTheDocument()
    expect(screen.queryByText('Secret project content')).not.toBeInTheDocument()
  })

  it('renders the route for authenticated users', () => {
    renderAt('/projects/42', { isAuthenticated: true, loading: false })
    expect(screen.getByText('Secret project content')).toBeInTheDocument()
  })

  it('shows a loader (not a redirect) while the session is being checked', () => {
    renderAt('/projects/42', { isAuthenticated: false, loading: true })
    expect(screen.getByRole('status', { name: 'Checking your session…' })).toBeInTheDocument()
    expect(screen.queryByText(/Login page/)).not.toBeInTheDocument()
  })
})
