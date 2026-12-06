import { apiClient } from './apiClient'

export async function fetchTeachers() {
  const response = await apiClient.get('/teachers')
  return response.data
}

export async function createTeacher(payload) {
  const response = await apiClient.post('/teachers', payload)
  return response.data
}

export async function updateTeacher(teacherId, payload) {
  const response = await apiClient.patch(`/teachers/${teacherId}`, payload)
  return response.data
}

export async function provisionTeacherAccount(teacherId, payload) {
  const response = await apiClient.post(`/teachers/${teacherId}/account`, payload)
  return response.data
}

export async function fetchMyTeacherProfile() {
  const response = await apiClient.get('/teachers/me/profile')
  return response.data
}
