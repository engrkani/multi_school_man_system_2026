import { apiClient } from './apiClient'

export async function fetchSchools(config = {}) {
  const response = await apiClient.get('/platform/schools', config)
  return response.data
}

export async function createSchool(payload) {
  const response = await apiClient.post('/platform/schools', payload)
  return response.data
}

export async function getSchool(schoolId) {
  const response = await apiClient.get(`/platform/schools/${schoolId}`)
  return response.data
}

export async function updateSchool(schoolId, payload) {
  const response = await apiClient.patch(`/platform/schools/${schoolId}`, payload)
  return response.data
}

export async function activateSchool(schoolId) {
  const response = await apiClient.post(`/platform/schools/${schoolId}/activate`)
  return response.data
}

export async function suspendSchool(schoolId) {
  const response = await apiClient.post(`/platform/schools/${schoolId}/suspend`)
  return response.data
}

export async function reactivateSchool(schoolId) {
  const response = await apiClient.post(`/platform/schools/${schoolId}/reactivate`)
  return response.data
}

export async function createInitialSchoolAdmin(schoolId, payload) {
  const response = await apiClient.post(
    `/platform/schools/${schoolId}/initial-admin`,
    payload,
  )
  return response.data
}

export async function fetchPlatformUsers(config = {}) {
  const response = await apiClient.get('/platform/users', config)
  return response.data
}

export async function resetUserPassword(userId, payload) {
  const response = await apiClient.post(
    `/platform/users/${userId}/reset-password`,
    payload,
  )
  return response.data
}

export async function getSchoolSubscription(schoolId) {
  const response = await apiClient.get(`/platform/schools/${schoolId}/subscription`)
  return response.data
}

export async function activateSchoolSubscription(schoolId, payload, config = {}) {
  const response = await apiClient.post(`/platform/schools/${schoolId}/subscription/activate`, payload, config)
  return response.data
}

export async function updateSchoolSubscription(schoolId, payload, config = {}) {
  const response = await apiClient.post(`/platform/schools/${schoolId}/subscription/update`, payload, config)
  return response.data
}

export async function renewSchoolSubscription(schoolId, payload, config = {}) {
  const response = await apiClient.post(`/platform/schools/${schoolId}/subscription/renew`, payload, config)
  return response.data
}
