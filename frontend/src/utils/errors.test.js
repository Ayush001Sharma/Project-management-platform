import { describe, expect, it } from 'vitest'

import { axiosError } from '../test/renderApp'
import { GENERIC_ERROR_MESSAGE, NETWORK_ERROR_MESSAGE, SERVER_ERROR_MESSAGE, getApiError } from './errors'

describe('getApiError', () => {
  it('reads the message from the error envelope', () => {
    const error = axiosError(401, { success: false, message: 'Invalid email or password', errors: null })
    expect(getApiError(error)).toEqual({ message: 'Invalid email or password', fieldErrors: {}, status: 401 })
  })

  it('maps 422 validation errors to field names (first message per field)', () => {
    const error = axiosError(422, {
      success: false,
      message: 'Validation failed',
      errors: [
        { field: 'email', message: 'value is not a valid email address' },
        { field: 'password', message: 'Password must contain at least one letter and one digit' },
        { field: 'email', message: 'second email message is ignored' },
      ],
    })
    expect(getApiError(error)).toEqual({
      message: 'Validation failed',
      fieldErrors: {
        email: 'value is not a valid email address',
        password: 'Password must contain at least one letter and one digit',
      },
      status: 422,
    })
  })

  it('ignores non-list errors such as the 403 {action} object', () => {
    const error = axiosError(403, { success: false, message: 'Only the project owner can update this project', errors: { action: 'project:update' } })
    expect(getApiError(error)).toEqual({
      message: 'Only the project owner can update this project',
      fieldErrors: {},
      status: 403,
    })
  })

  it('handles a 409 conflict', () => {
    const error = axiosError(409, { success: false, message: 'Email is already registered', errors: null })
    expect(getApiError(error)).toMatchObject({ message: 'Email is already registered', status: 409 })
  })

  it('reports network failures (no response)', () => {
    const error = new Error('Network Error')
    error.code = 'ERR_NETWORK'
    error.request = {}
    expect(getApiError(error)).toEqual({ message: NETWORK_ERROR_MESSAGE, fieldErrors: {}, status: 0 })
  })

  it('reports timeouts as network failures', () => {
    const error = new Error('timeout')
    error.code = 'ECONNABORTED'
    expect(getApiError(error).message).toBe(NETWORK_ERROR_MESSAGE)
  })

  it.each([500, 502, 503])('hides the details of a %i response', (status) => {
    const error = axiosError(status, { success: false, message: 'internal detail', errors: null })
    expect(getApiError(error)).toEqual({ message: SERVER_ERROR_MESSAGE, fieldErrors: {}, status })
  })

  it('falls back to a generic message for unexpected shapes', () => {
    expect(getApiError(axiosError(400, '<html>bad gateway</html>')).message).toBe(GENERIC_ERROR_MESSAGE)
    expect(getApiError(new Error('boom')).message).toBe(GENERIC_ERROR_MESSAGE)
    expect(getApiError(undefined).message).toBe(GENERIC_ERROR_MESSAGE)
  })
})
