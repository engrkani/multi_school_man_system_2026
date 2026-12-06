import { apiClient } from './apiClient'

export async function fetchDashboard({ months = 6 } = {}) {
  const response = await apiClient.get('/dashboard', { params: { months } })
  return response.data
}
