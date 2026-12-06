import { apiClient } from './apiClient'

export async function login(credentials) {
  const response = await apiClient.post('/auth/login', credentials)
  return response.data
}

export async function refreshSession() {
  const response = await apiClient.post('/auth/refresh')
  return response.data
}

export async function logoutSession() {
  await apiClient.post('/auth/logout')
}

export async function fetchCurrentUser() {
  const response = await apiClient.get('/auth/me')
  return response.data
}

export async function changePassword(payload) {
  const response = await apiClient.post('/auth/password', payload)
  return response.data
}
