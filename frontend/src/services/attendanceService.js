import { apiClient } from './apiClient'

export async function fetchAttendanceRecords(params = {}) {
  const response = await apiClient.get('/attendance', { params })
  return response.data
}

export async function fetchAttendanceSummary(params = {}) {
  const response = await apiClient.get('/attendance/summary', { params })
  return response.data
}

export async function createAttendanceRecord(payload) {
  const response = await apiClient.post('/attendance', payload)
  return response.data
}

export async function updateAttendanceRecord(recordId, payload) {
  const response = await apiClient.patch(`/attendance/${recordId}`, payload)
  return response.data
}
