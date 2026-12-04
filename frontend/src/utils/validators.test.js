import { describe, expect, it } from 'vitest'

import {
  utf8ByteLength,
  validateEmail,
  validateLogin,
  validateName,
  validatePassword,
  validateRegistration,
} from './validators'

describe('validateName', () => {
  it('requires a non-blank name', () => {
    expect(validateName('')).toBe('Name is required')
    expect(validateName('   ')).toBe('Name is required')
    expect(validateName(undefined)).toBe('Name is required')
  })

  it('trims before checking the 100 character limit', () => {
    expect(validateName(`  ${'a'.repeat(100)}  `)).toBe('')
    expect(validateName('a'.repeat(101))).toBe('Name must be at most 100 characters')
  })
})

describe('validateEmail', () => {
  it.each(['ada@example.com', '  ADA@Example.COM  ', 'a.b+c@sub.example.org'])('accepts %s', (email) => {
    expect(validateEmail(email)).toBe('')
  })

  it.each(['', 'ada', 'ada@', 'ada@example', '@example.com', 'a b@example.com'])('rejects %j', (email) => {
    expect(validateEmail(email)).not.toBe('')
  })
})

describe('validatePassword', () => {
  it('accepts a valid password', () => {
    expect(validatePassword('secret123')).toBe('')
  })

  it.each([
    ['', 'Password is required'],
    ['abc12', 'Password must be at least 8 characters'],
    ['abcdefgh', 'Password must contain at least one letter and one digit'],
    ['12345678', 'Password must contain at least one letter and one digit'],
  ])('rejects %j', (password, message) => {
    expect(validatePassword(password)).toBe(message)
  })

  it('limits the password to 72 UTF-8 bytes, not characters', () => {
    expect(validatePassword(`a1${'x'.repeat(70)}`)).toBe('') // exactly 72 bytes
    expect(validatePassword(`a1${'x'.repeat(71)}`)).toBe('Password must be at most 72 bytes')
    const multiByte = `a1${'é'.repeat(40)}` // 42 characters, 82 bytes
    expect(utf8ByteLength(multiByte)).toBe(82)
    expect(validatePassword(multiByte)).toBe('Password must be at most 72 bytes')
  })
})

describe('validateRegistration', () => {
  const valid = { name: 'Ada', email: 'ada@example.com', password: 'secret123', confirmPassword: 'secret123' }

  it('returns no errors for valid input', () => {
    expect(validateRegistration(valid)).toEqual({})
  })

  it('reports mismatched passwords', () => {
    expect(validateRegistration({ ...valid, confirmPassword: 'secret124' })).toEqual({
      confirmPassword: 'Passwords do not match',
    })
  })

  it('reports every invalid field at once', () => {
    const errors = validateRegistration({ name: '', email: 'x', password: 'short', confirmPassword: '' })
    expect(Object.keys(errors).sort()).toEqual(['confirmPassword', 'email', 'name', 'password'])
  })
})

describe('validateLogin', () => {
  it('only checks presence and email format', () => {
    expect(validateLogin({ email: 'ada@example.com', password: 'x' })).toEqual({})
    expect(validateLogin({ email: '', password: '' })).toEqual({
      email: 'Email is required',
      password: 'Password is required',
    })
  })
})
