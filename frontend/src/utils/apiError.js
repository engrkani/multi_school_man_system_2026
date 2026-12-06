export function getApiErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  const detail = error?.response?.data?.detail

  if (typeof detail === 'string' && detail.trim()) {
    return detail
  }

  if (Array.isArray(detail) && detail.length > 0) {
    return detail[0]?.msg ?? fallback
  }

  if (error?.code === 'ECONNABORTED') {
    return 'The request timed out. Check that the API is running and try again.'
  }

  if (error?.message === 'Network Error') {
    return 'The API could not be reached. Check that the backend is running.'
  }

  return error?.message || fallback
}
