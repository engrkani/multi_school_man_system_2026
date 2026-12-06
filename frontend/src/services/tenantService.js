import { apiClient } from './apiClient'

export async function fetchTenantContext() {
  const response = await apiClient.get('/tenant/context')
  return response.data
}
