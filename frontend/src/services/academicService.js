import { apiClient } from './apiClient'

export async function fetchSessions() {
  const response = await apiClient.get('/sessions')
  return response.data
}

export async function createSession(payload) {
  const response = await apiClient.post('/sessions', payload)
  return response.data
}

export async function updateSession(sessionId, payload) {
  const response = await apiClient.patch(`/sessions/${sessionId}`, payload)
  return response.data
}

export async function activateSession(sessionId) {
  const response = await apiClient.post(`/sessions/${sessionId}/activate`)
  return response.data
}

export async function fetchTerms(sessionId) {
  const response = await apiClient.get(`/sessions/${sessionId}/terms`)
  return response.data
}

export async function createTerm(sessionId, payload) {
  const response = await apiClient.post(`/sessions/${sessionId}/terms`, payload)
  return response.data
}

export async function updateTerm(sessionId, termId, payload) {
  const response = await apiClient.patch(`/sessions/${sessionId}/terms/${termId}`, payload)
  return response.data
}

export async function activateTerm(sessionId, termId) {
  const response = await apiClient.post(`/sessions/${sessionId}/terms/${termId}/activate`)
  return response.data
}

export async function fetchClassLevels() {
  const response = await apiClient.get('/class-levels')
  return response.data
}

export async function createClassLevel(payload) {
  const response = await apiClient.post('/class-levels', payload)
  return response.data
}

export async function updateClassLevel(classLevelId, payload) {
  const response = await apiClient.patch(`/class-levels/${classLevelId}`, payload)
  return response.data
}

export async function fetchClassArms(classLevelId) {
  const response = await apiClient.get(`/class-levels/${classLevelId}/arms`)
  return response.data
}

export async function createClassArm(classLevelId, payload) {
  const response = await apiClient.post(`/class-levels/${classLevelId}/arms`, payload)
  return response.data
}

export async function updateClassArm(classLevelId, classArmId, payload) {
  const response = await apiClient.patch(
    `/class-levels/${classLevelId}/arms/${classArmId}`,
    payload,
  )
  return response.data
}

export async function fetchSubjects() {
  const response = await apiClient.get('/subjects')
  return response.data
}

export async function createSubject(payload) {
  const response = await apiClient.post('/subjects', payload)
  return response.data
}

export async function updateSubject(subjectId, payload) {
  const response = await apiClient.patch(`/subjects/${subjectId}`, payload)
  return response.data
}
