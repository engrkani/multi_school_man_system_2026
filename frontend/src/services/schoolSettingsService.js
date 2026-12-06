import { apiClient } from './apiClient'

export async function fetchSchoolSettings() {
  const response = await apiClient.get('/school/settings')
  return response.data
}

export async function updateSchoolSettings(payload) {
  const response = await apiClient.patch('/school/settings', payload)
  return response.data
}

export async function fetchSchoolLogo() {
  const response = await apiClient.get('/school/logo', { responseType: 'blob' })
  return URL.createObjectURL(response.data)
}

export async function uploadSchoolLogo(file) {
  const formData = new FormData()
  formData.append('file', file)
  const response = await apiClient.post('/school/logo', formData)
  return response.data
}
