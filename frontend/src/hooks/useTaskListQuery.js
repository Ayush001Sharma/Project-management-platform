import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { useDebouncedValue } from './useDebouncedValue'

export const PAGE_SIZE = 10
export const SEARCH_DEBOUNCE_MS = 400
export const DEFAULT_SORT = { sort_by: 'created_at', order: 'desc' }

function readPage(value) {
  const page = Number.parseInt(value ?? '1', 10)
  return Number.isFinite(page) && page > 0 ? page : 1
}

/**
 * Task-list state kept in the URL query string (?search=&status=&priority=
 * &sort_by=&order=&page=), so refresh and Back restore it. Default values are
 * left out of the URL. The search box is debounced before it reaches the URL.
 *
 * @param {{withSort?: boolean}} options include sort_by/order in the API params
 * @returns state, setters and `apiParams` for the list endpoint
 */
export function useTaskListQuery({ withSort = false } = {}) {
  const [searchParams, setSearchParams] = useSearchParams()
  const urlSearch = searchParams.get('search') ?? ''
  const status = searchParams.get('status') ?? ''
  const priority = searchParams.get('priority') ?? ''
  const sortBy = searchParams.get('sort_by') || DEFAULT_SORT.sort_by
  const order = searchParams.get('order') || DEFAULT_SORT.order
  const page = readPage(searchParams.get('page'))
  const hasFilters = Boolean(urlSearch || status || priority)

  // React Router applies navigations as transitions, so a second change made before
  // the first one commits would otherwise start from the OLD query string and drop
  // the first change. Each update therefore builds on the latest query we asked
  // for; once the URL catches up (or changes externally, e.g. Back) we follow it.
  const currentQuery = searchParams.toString()
  const requested = useRef({ latest: currentQuery, pending: [] })
  useEffect(() => {
    const state = requested.current
    const index = state.pending.indexOf(currentQuery)
    if (index === -1) {
      state.pending = [] // external navigation (Back/Forward, a link): adopt it
      state.latest = currentQuery
    } else {
      state.pending = state.pending.slice(index + 1)
      if (state.pending.length === 0) state.latest = currentQuery
    }
  }, [currentQuery])

  /** Update query params; any change other than `page` goes back to page 1. */
  function updateParams(changes, { replace = false } = {}) {
    const next = new URLSearchParams(requested.current.latest)
    for (const [key, value] of Object.entries(changes)) {
      if (value && value !== DEFAULT_SORT[key]) next.set(key, String(value))
      else next.delete(key)
    }
    if (!('page' in changes) || changes.page === 1) next.delete('page')
    const query = next.toString()
    requested.current.latest = query
    requested.current.pending.push(query)
    setSearchParams(next, { replace })
  }

  // Search box: typed text is debounced before it reaches the URL (and the API).
  const [searchInput, setSearchInput] = useState(urlSearch)
  const debouncedSearch = useDebouncedValue(searchInput, SEARCH_DEBOUNCE_MS)

  // When the URL changes from outside (Back button, Clear filters), mirror it in the box.
  const [syncedUrlSearch, setSyncedUrlSearch] = useState(urlSearch)
  if (urlSearch !== syncedUrlSearch) {
    setSyncedUrlSearch(urlSearch)
    if (urlSearch !== searchInput.trim()) setSearchInput(urlSearch)
  }

  // Push the debounced text to the URL. This must run only when the debounced text
  // changes (not when the URL does, or Back would be undone), so it reads the
  // current URL value and updater through a ref.
  const latest = useRef({ urlSearch, updateParams })
  useEffect(() => {
    latest.current = { urlSearch, updateParams }
  })
  useEffect(() => {
    const term = debouncedSearch.trim()
    if (term !== latest.current.urlSearch) latest.current.updateParams({ search: term }, { replace: true })
  }, [debouncedSearch])

  const apiParams = withSort
    ? { search: urlSearch, status, priority, sort_by: sortBy, order, page, limit: PAGE_SIZE }
    : { search: urlSearch, status, priority, page, limit: PAGE_SIZE }

  return {
    searchInput,
    status,
    priority,
    sortBy,
    order,
    page,
    hasFilters,
    apiParams,
    /** field: 'search' | 'status' | 'priority' | 'sort_by' | 'order' */
    setFilter(field, value) {
      if (field === 'search') setSearchInput(value)
      else updateParams({ [field]: value })
    },
    setPage(next) {
      updateParams({ page: next })
    },
    clearFilters() {
      setSearchInput('')
      updateParams({ search: '', status: '', priority: '' })
    },
    /** Any other list-related query param (e.g. My Tasks' `scope`). */
    getParam(key) {
      return searchParams.get(key) ?? ''
    },
    /** Set (or clear with '') another query param; goes back to page 1. */
    setParam(key, value) {
      updateParams({ [key]: value })
    },
  }
}
