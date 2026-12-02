export const NETWORK_ERROR_MESSAGE = 'Cannot reach the server. Check your connection and try again.'
export const SERVER_ERROR_MESSAGE = 'Something went wrong. Please try again later.'
export const GENERIC_ERROR_MESSAGE = 'Something went wrong. Please try again.'

/**
 * Turn an Axios error into something a form can display.
 *
 * The backend always answers errors with {success: false, message, errors}. For
 * validation and business-rule failures `errors` is a list of {field, message},
 * which becomes `fieldErrors` ({[field]: message}, first message per field).
 *
 * @returns {{message: string, fieldErrors: Record<string, string>, status: number}}
 *   status is 0 when the server could not be reached.
 */
export function getApiError(error) {
  if (!error?.response) {
    const isNetwork = Boolean(error?.request) || error?.code === 'ERR_NETWORK' || error?.code === 'ECONNABORTED'
    return {
      message: isNetwork ? NETWORK_ERROR_MESSAGE : GENERIC_ERROR_MESSAGE,
      fieldErrors: {},
      status: 0,
    }
  }

  const { status, data } = error.response
  if (status >= 500) {
    return { message: SERVER_ERROR_MESSAGE, fieldErrors: {}, status }
  }

  const fieldErrors = {}
  if (Array.isArray(data?.errors)) {
    for (const item of data.errors) {
      if (item && typeof item.field === 'string' && typeof item.message === 'string' && !fieldErrors[item.field]) {
        fieldErrors[item.field] = item.message
      }
    }
  }

  const message = typeof data?.message === 'string' && data.message ? data.message : GENERIC_ERROR_MESSAGE
  return { message, fieldErrors, status }
}

/**
 * Every message in the envelope's `errors` list, in order (e.g. all unmet
 * conditions of a 422 "Task cannot be marked as Completed"). [] otherwise.
 */
export function getErrorDetails(error) {
  const list = error?.response?.data?.errors
  if (!Array.isArray(list)) return []
  return list.map((item) => item?.message).filter((message) => typeof message === 'string' && message)
}
