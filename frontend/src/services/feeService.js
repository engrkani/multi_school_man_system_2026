import { apiClient } from './apiClient'

export async function fetchFeeCategories() {
  const response = await apiClient.get('/fees/categories')
  return response.data
}

export async function createFeeCategory(payload) {
  const response = await apiClient.post('/fees/categories', payload)
  return response.data
}

export async function updateFeeCategory(categoryId, payload) {
  const response = await apiClient.patch(`/fees/categories/${categoryId}`, payload)
  return response.data
}

export async function fetchFeeStructures(params = {}) {
  const response = await apiClient.get('/fees/structures', { params })
  return response.data
}

export async function createFeeStructure(payload) {
  const response = await apiClient.post('/fees/structures', payload)
  return response.data
}

export async function updateFeeStructure(structureId, payload) {
  const response = await apiClient.patch(`/fees/structures/${structureId}`, payload)
  return response.data
}

export async function allocateFeeStructure(structureId) {
  const response = await apiClient.post(`/fees/structures/${structureId}/allocate`)
  return response.data
}

export async function fetchStudentFees(params = {}) {
  const response = await apiClient.get('/fees/student', { params })
  return response.data
}

export async function createStudentFee(payload) {
  const response = await apiClient.post('/fees/student', payload)
  return response.data
}

export async function updateStudentFee(studentFeeId, payload) {
  const response = await apiClient.patch(`/fees/student/${studentFeeId}`, payload)
  return response.data
}

export async function fetchFeeSummary(params = {}) {
  const response = await apiClient.get('/fees/summary', { params })
  return response.data
}
