import { apiClient } from './apiClient'

export async function fetchClassTeacherAssignments() {
  const response = await apiClient.get('/class-teacher-assignments')
  return response.data
}

export async function createClassTeacherAssignment(payload) {
  const response = await apiClient.post('/class-teacher-assignments', payload)
  return response.data
}

export async function updateClassTeacherAssignment(assignmentId, payload) {
  const response = await apiClient.patch(`/class-teacher-assignments/${assignmentId}`, payload)
  return response.data
}

export async function deleteClassTeacherAssignment(assignmentId) {
  await apiClient.delete(`/class-teacher-assignments/${assignmentId}`)
}
