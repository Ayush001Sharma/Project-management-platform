import { useCallback, useEffect, useRef, useState } from 'react'
import axios from 'axios'

import { getApiError } from '../utils/errors'

/**
 * Load data for a view with loading / error / success states.
 *
 * `fetcher({signal})` runs whenever `deps` (primitives) change, and on reload().
 * Out-of-order responses can never win: each run aborts the previous request and
 * only the latest run may update state (request-key guard).
 *
 * `loading` is derived (the latest request has not settled yet), and `data` keeps
 * the previous result while a refetch is in flight, so lists don't flash empty.
 *
 * @returns {{data, error, loading, reload, setData}}
 *   error is getApiError(...) output ({message, fieldErrors, status}) or null.
 */
export function useApiResource(fetcher, deps) {
  const [reloadCount, setReloadCount] = useState(0)
  const requestKey = JSON.stringify([...deps, reloadCount])
  const [result, setResult] = useState({ key: null, data: null, error: null })
  const latestKey = useRef(requestKey)
  const fetcherRef = useRef(fetcher)

  useEffect(() => {
    fetcherRef.current = fetcher
  })

  useEffect(() => {
    latestKey.current = requestKey
    const controller = new AbortController()

    fetcherRef
      .current({ signal: controller.signal })
      .then((data) => {
        if (latestKey.current === requestKey) setResult({ key: requestKey, data, error: null })
      })
      .catch((error) => {
        if (axios.isCancel(error) || latestKey.current !== requestKey) return
        setResult((current) => ({ key: requestKey, data: current.data, error: getApiError(error) }))
      })

    return () => controller.abort()
  }, [requestKey])

  const reload = useCallback(() => setReloadCount((count) => count + 1), [])
  const setData = useCallback((updater) => {
    setResult((current) => ({
      ...current,
      data: typeof updater === 'function' ? updater(current.data) : updater,
    }))
  }, [])

  const loading = result.key !== requestKey
  return { data: result.data, error: loading ? null : result.error, loading, reload, setData }
}
