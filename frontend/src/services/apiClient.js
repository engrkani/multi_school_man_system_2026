import axios from 'axios'

const configuredBaseUrl = import.meta.env.VITE_API_URL || '/api/v1'

export const apiBaseUrl = configuredBaseUrl.replace(/\/$/, '')

export const apiDocsUrl =
  import.meta.env.VITE_API_DOCS_URL || apiBaseUrl.replace(/\/api\/v1$/, '/docs')

let accessToken = null
let tenantSchoolId = null
let refreshHandler = null
let refreshPromise = null

async function blobToText(blob) {
  if (!blob) return ''
  if (typeof blob.text === 'function') return blob.text()
  if (typeof blob.arrayBuffer === 'function') {
    return new TextDecoder().decode(await blob.arrayBuffer())
  }
  return ''
}

export async function normalizeApiError(error) {
  const data = error?.response?.data
  if (!data || typeof Blob === 'undefined' || !(data instanceof Blob)) {
    return error
  }

  try {
    const text = await blobToText(data)
    if (!text.trim()) return error
    try {
      error.response.data = JSON.parse(text)
    } catch {
      error.response.data = { detail: text.trim() }
    }
  } catch {
    return error
  }

  return error
}

export function setAccessToken(token) {
  accessToken = token
}

export function setTenantSchoolId(schoolId) {
  tenantSchoolId = schoolId
}

export function setRefreshHandler(handler) {
  refreshHandler = handler
}

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10000,
  withCredentials: true,
  headers: {
    Accept: 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }

  if (tenantSchoolId && !config.skipTenantHeader) {
    config.headers['X-School-Id'] = tenantSchoolId
  } else if (config.headers?.['X-School-Id']) {
    delete config.headers['X-School-Id']
  }

  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    await normalizeApiError(error)
    const originalRequest = error?.config
    const status = error?.response?.status
    const requestUrl = originalRequest?.url ?? ''

    const isAuthRequest =
      requestUrl.includes('/auth/login') ||
      requestUrl.includes('/auth/refresh') ||
      requestUrl.includes('/auth/logout') ||
      requestUrl.includes('/student-portal/auth/')

    if (status !== 401 || !originalRequest || originalRequest._retry || isAuthRequest) {
      return Promise.reject(error)
    }

    if (!refreshHandler) {
      return Promise.reject(error)
    }

    originalRequest._retry = true

    try {
      if (!refreshPromise) {
        refreshPromise = Promise.resolve()
          .then(() => refreshHandler())
          .finally(() => {
            refreshPromise = null
          })
      }

      const refreshedToken = await refreshPromise
      if (!refreshedToken) {
        return Promise.reject(error)
      }

      originalRequest.headers.Authorization = `Bearer ${refreshedToken}`
      return apiClient(originalRequest)
    } catch (refreshError) {
      return Promise.reject(refreshError)
    }
  },
)
