import { api, unwrap } from './api'

/** POST /auth/register -> the created user {id, name, email, created_at}. */
export async function register({ name, email, password }) {
  return unwrap(await api.post('/auth/register', { name, email, password }))
}

/** POST /auth/login -> {access_token, token_type, user}. */
export async function login({ email, password }) {
  return unwrap(await api.post('/auth/login', { email, password }))
}

/** POST /auth/logout. Stateless on the server: the client must discard the token. */
export async function logout() {
  await api.post('/auth/logout')
}

/** GET /auth/me -> the current user. */
export async function me() {
  return unwrap(await api.get('/auth/me'))
}
