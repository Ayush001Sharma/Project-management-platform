import { afterAll, beforeAll, describe, expect, it } from 'vitest'

import { formatDate, formatDateTime, isOverdue, localInputToUtcIso, utcIsoToLocalInput } from './dates'

// A fixed non-UTC zone with no DST (UTC+05:30) proves values are shown in local time.
const originalTz = process.env.TZ
beforeAll(() => {
  process.env.TZ = 'Asia/Kolkata'
})
afterAll(() => {
  process.env.TZ = originalTz
})

describe('formatDate / formatDateTime', () => {
  it('shows a UTC timestamp in the local timezone', () => {
    // 20:00 UTC on Dec 3 is already Dec 4 (01:30) in UTC+05:30.
    expect(formatDate('2026-12-03T20:00:00Z', 'en-US')).toBe('Dec 4, 2026')
    expect(formatDateTime('2026-12-03T20:00:00Z', 'en-US')).toBe('Dec 4, 2026, 1:30 AM')
  })

  it.each([null, undefined, '', 'not a date'])('returns an empty string for %j', (value) => {
    expect(formatDate(value)).toBe('')
    expect(formatDateTime(value)).toBe('')
  })
})

describe('isOverdue', () => {
  const now = new Date('2026-12-03T12:00:00Z')

  it('is true for a past due date on an unfinished task', () => {
    expect(isOverdue('2026-12-03T11:59:00Z', 'Todo', now)).toBe(true)
    expect(isOverdue('2026-01-01T00:00:00Z', 'In Progress', now)).toBe(true)
  })

  it('is false for future dates, completed tasks and missing dates', () => {
    expect(isOverdue('2026-12-03T12:01:00Z', 'Todo', now)).toBe(false)
    expect(isOverdue('2026-01-01T00:00:00Z', 'Completed', now)).toBe(false)
    expect(isOverdue(null, 'Todo', now)).toBe(false)
    expect(isOverdue('garbage', 'Todo', now)).toBe(false)
  })
})

describe('datetime-local conversion', () => {
  it('treats the input as local time and sends UTC', () => {
    expect(localInputToUtcIso('2026-12-04T01:30')).toBe('2026-12-03T20:00:00.000Z')
    expect(localInputToUtcIso('')).toBeNull()
  })

  it('round-trips a UTC value through the input format', () => {
    expect(utcIsoToLocalInput('2026-12-03T20:00:00Z')).toBe('2026-12-04T01:30')
    expect(localInputToUtcIso(utcIsoToLocalInput('2026-12-03T20:00:00Z'))).toBe('2026-12-03T20:00:00.000Z')
    expect(utcIsoToLocalInput(null)).toBe('')
  })
})
