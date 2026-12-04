import { AxiosError } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { tokenStorage } from '../utils/tokenStorage'
import { api, setUnauthorizedHandler } from './api'

let seenHeaders
function respondWith(status, data = {}) {
  api.defaults.adapter = async (config) => {
    seenHeaders = config.headers
    const response = { status, data, headers: {}, config, statusText: String(status) }
    if (status >= 400) {
      throw new AxiosError(`Request failed with status code ${status}`, 'ERR_BAD_REQUEST', config, null, response)
    }
    return response
  }
}

describe('api client', () => {
  const originalAdapter = api.defaults.adapter
  let handler
  let unregister

  beforeEach(() => {
    handler = vi.fn()
    unregister = setUnauthorizedHandler(handler)
  })

  afterEach(() => {
    unregister()
    api.defaults.adapter = originalAdapter
  })

  it('attaches the bearer token when one is stored', async () => {
    tokenStorage.set('abc.def.ghi')
    respondWith(200, { success: true, data: 1 })
    await api.get('/auth/me')
    expect(seenHeaders.Authorization).toBe('Bearer abc.def.ghi')
  })

  it('sends no Authorization header without a token', async () => {
    respondWith(200, { success: true, data: 1 })
    await api.get('/projects')
    expect(seenHeaders.Authorization).toBeUndefined()
  })

  it('on 401 from a protected endpoint, clears the token and calls the handler once', async () => {
    tokenStorage.set('expired')
    respondWith(401, { success: false, message: 'Token has expired', errors: null })
    await expect(api.get('/projects')).rejects.toBeInstanceOf(AxiosError)
    await expect(api.get('/tasks')).rejects.toBeInstanceOf(AxiosError)
    expect(tokenStorage.get()).toBeNull()
    expect(handler).toHaveBeenCalledTimes(1)
  })

  it.each(['/auth/login', '/auth/register', '/auth/logout'])('ignores 401 from %s', async (url) => {
    tokenStorage.set('still-here')
    respondWith(401, { success: false, message: 'Invalid email or password', errors: null })
    await expect(api.post(url, {})).rejects.toBeInstanceOf(AxiosError)
    expect(handler).not.toHaveBeenCalled()
    expect(tokenStorage.get()).toBe('still-here')
  })

  it('does not treat 403 as an expired session', async () => {
    tokenStorage.set('valid')
    respondWith(403, { success: false, message: 'Forbidden', errors: null })
    await expect(api.get('/projects/1')).rejects.toBeInstanceOf(AxiosError)
    expect(handler).not.toHaveBeenCalled()
    expect(tokenStorage.get()).toBe('valid')
  })
})
