import { apiClient } from './apiClient'

export async function fetchSubjectAssignments() {
  const response = await apiClient.get('/subject-assignments')
  return response.data
}

export async function createSubjectAssignment(payload) {
  const response = await apiClient.post('/subject-assignments', payload)
  return response.data
}

export async function updateSubjectAssignment(assignmentId, payload) {
  const response = await apiClient.patch(`/subject-assignments/${assignmentId}`, payload)
  return response.data
}

export async function deleteSubjectAssignment(assignmentId) {
  await apiClient.delete(`/subject-assignments/${assignmentId}`)
}
