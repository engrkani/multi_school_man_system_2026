import { apiClient } from './apiClient'

export async function fetchReportVerification(reference) {
  const response = await apiClient.get(`/report-verification/${encodeURIComponent(reference)}`, {
    skipTenantHeader: true,
  })
  return response.data
}
