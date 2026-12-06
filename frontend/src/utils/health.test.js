import { describe, expect, it } from 'vitest'

import { getOverallHealth } from './health'

describe('getOverallHealth', () => {
  it('reports checking before results arrive', () => {
    expect(getOverallHealth(null, null)).toBe('checking')
  })

  it('reports operational when API and database are online', () => {
    expect(getOverallHealth({ status: 'online' }, { status: 'online' })).toBe('operational')
  })

  it('reports degraded when only the database is unavailable', () => {
    expect(getOverallHealth({ status: 'online' }, { status: 'offline' })).toBe('degraded')
  })

  it('reports offline when the API is unavailable', () => {
    expect(getOverallHealth({ status: 'offline' }, { status: 'offline' })).toBe('offline')
  })
})
