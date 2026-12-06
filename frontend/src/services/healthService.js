import { apiClient } from './apiClient'

export async function fetchHealth() {
  const response = await apiClient.get('/health')
  return response.data
}

export async function fetchDatabaseHealth() {
  const response = await apiClient.get('/health/database')
  return response.data
}
