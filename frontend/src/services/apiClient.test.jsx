import { describe, expect, it } from 'vitest'

import { normalizeApiError } from './apiClient'
import { getApiErrorMessage } from '../utils/apiError'

describe('normalizeApiError', () => {
  it('parses JSON blob error bodies into response data', async () => {
    const error = {
      response: {
        status: 409,
        data: new Blob(
          [JSON.stringify({ detail: 'All results must be published before a report can be generated.' })],
          { type: 'application/json' },
        ),
      },
    }

    const normalized = await normalizeApiError(error)

    expect(normalized.response.data).toEqual({
      detail: 'All results must be published before a report can be generated.',
    })
    expect(getApiErrorMessage(normalized, 'Action failed.')).toBe(
      'All results must be published before a report can be generated.',
    )
  })

  it('leaves non-blob errors unchanged', async () => {
    const error = { response: { status: 422, data: { detail: 'Missing scores.' } } }
    await expect(normalizeApiError(error)).resolves.toBe(error)
  })

  it('uses the generic network message only without a response', () => {
    expect(getApiErrorMessage({ message: 'Network Error' }, 'Action failed.')).toBe(
      'The API could not be reached. Check that the backend is running.',
    )
  })
})
