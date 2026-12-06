import { apiClient } from './apiClient'

export async function fetchStudents() {
  const response = await apiClient.get('/students')
  return response.data
}

export async function createStudent(payload) {
  const response = await apiClient.post('/students', payload)
  return response.data
}

export async function updateStudent(studentId, payload) {
  const response = await apiClient.patch(`/students/${studentId}`, payload)
  return response.data
}

export async function fetchGuardians() {
  const response = await apiClient.get('/guardians')
  return response.data
}

export async function createGuardian(payload) {
  const response = await apiClient.post('/guardians', payload)
  return response.data
}

export async function updateGuardian(guardianId, payload) {
  const response = await apiClient.patch(`/guardians/${guardianId}`, payload)
  return response.data
}

export async function fetchStudentGuardians(studentId) {
  const response = await apiClient.get(`/students/${studentId}/guardians`)
  return response.data
}

export async function linkStudentGuardian(studentId, payload) {
  const response = await apiClient.post(`/students/${studentId}/guardians`, payload)
  return response.data
}

export async function updateStudentGuardian(studentId, linkId, payload) {
  const response = await apiClient.patch(
    `/students/${studentId}/guardians/${linkId}`,
    payload,
  )
  return response.data
}

export async function unlinkStudentGuardian(studentId, linkId) {
  await apiClient.delete(`/students/${studentId}/guardians/${linkId}`)
}

export async function fetchEnrollments() {
  const response = await apiClient.get('/enrollments')
  return response.data
}

export async function createEnrollment(payload) {
  const response = await apiClient.post('/enrollments', payload)
  return response.data
}

export async function updateEnrollment(enrollmentId, payload) {
  const response = await apiClient.patch(`/enrollments/${enrollmentId}`, payload)
  return response.data
}

export async function fetchStudentPortalAccess(studentId) {
  const response = await apiClient.get(`/students/${studentId}/portal-access`)
  return response.data
}

export async function issueStudentPortalAccess(studentId) {
  const response = await apiClient.post(`/students/${studentId}/portal-access/issue`)
  return response.data
}

export async function bulkIssueStudentPortalAccess(payload) {
  const response = await apiClient.post('/students/portal-access/bulk-issue', payload)
  return response.data
}

export async function reprintStudentPortalAccess(studentId) {
  const response = await apiClient.get(`/students/${studentId}/portal-access/reprint`)
  return response.data
}

export async function bulkReprintStudentPortalAccess(payload) {
  const response = await apiClient.post('/students/portal-access/bulk-reprint', payload)
  return response.data
}

export async function downloadStudentBulkImportTemplate() {
  const response = await apiClient.get('/students/bulk-import/template', { responseType: 'blob' })
  return response.data
}

export async function previewStudentBulkImport(formData) {
  const response = await apiClient.post('/students/bulk-import/preview', formData)
  return response.data
}

export async function importStudentBulkImport(formData) {
  const response = await apiClient.post('/students/bulk-import', formData)
  return response.data
}
