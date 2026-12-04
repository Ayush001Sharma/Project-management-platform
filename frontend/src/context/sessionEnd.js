import { SESSION_EXPIRED, SIGNED_OUT } from '../utils/messages'

/** Why the last session ended; recorded by AuthProvider, read by ProtectedRoute. */
export const SESSION_END = {
  EXPIRED: 'expired',
  SIGNED_OUT: 'signed_out',
}

/** location.state for the redirect to /login, depending on why the user is signed out. */
export function loginRedirectState(sessionEnd, location) {
  if (sessionEnd === SESSION_END.SIGNED_OUT) return SIGNED_OUT // fresh start after logging out
  if (sessionEnd === SESSION_END.EXPIRED) return { ...SESSION_EXPIRED, from: location }
  return { from: location }
}
