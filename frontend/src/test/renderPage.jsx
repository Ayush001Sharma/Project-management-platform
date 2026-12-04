import { render } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { vi } from 'vitest'

import { AuthContext } from '../context/authContextObject'
import { ToastProvider } from '../context/ToastProvider'

export const OWNER = { id: 'owner-1', name: 'Olivia Owner', email: 'olivia@example.com', created_at: '2026-11-01T10:00:00Z' }
export const MEMBER = { id: 'member-1', name: 'Max Member', email: 'max@example.com', created_at: '2026-11-02T10:00:00Z' }

/** Renders the current path + query so tests can assert URL state. */
function LocationDisplay() {
  const location = useLocation()
  return <output data-testid="location">{`${location.pathname}${location.search}`}</output>
}

/**
 * Render one page at `route` (matching `path`) as a signed-in `user`, with the
 * real toast provider and router. `extraRoutes` maps path -> text for redirect targets.
 */
export function renderPage(element, { path, route, user = OWNER, extraRoutes = {} }) {
  const auth = {
    user,
    token: 'test-token',
    isAuthenticated: true,
    loading: false,
    sessionEnd: null,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  }
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AuthContext.Provider value={auth}>
        <ToastProvider>
          <Routes>
            <Route
              path={path}
              element={
                <>
                  {element}
                  <LocationDisplay />
                </>
              }
            />
            {Object.entries(extraRoutes).map(([extraPath, text]) => (
              <Route key={extraPath} path={extraPath} element={<p>{text}</p>} />
            ))}
          </Routes>
        </ToastProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  )
}

/** A promise plus its resolve/reject, for controlling response order. */
export function deferred() {
  let resolve
  let reject
  const promise = new Promise((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}
