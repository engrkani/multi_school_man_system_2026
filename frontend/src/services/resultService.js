import { apiClient } from './apiClient'

export async function fetchResults() {
  const response = await apiClient.get('/results')
  return response.data
}

export async function createResult(payload) {
  const response = await apiClient.post('/results', payload)
  return response.data
}

export async function updateResult(resultId, payload) {
  const response = await apiClient.patch(`/results/${resultId}`, payload)
  return response.data
}

export async function calculateResults(payload) {
  const response = await apiClient.post('/results/calculate', payload)
  return response.data
}

export async function submitResult(resultId, note) {
  const response = await apiClient.post(
    `/results/${resultId}/submit`,
    note ? { note } : undefined,
  )
  return response.data
}

export async function verifyResult(resultId, note) {
  const response = await apiClient.post(
    `/results/${resultId}/verify`,
    note ? { note } : undefined,
  )
  return response.data
}

export async function approveResult(resultId, note) {
  const response = await apiClient.post(
    `/results/${resultId}/approve`,
    note ? { note } : undefined,
  )
  return response.data
}

export async function publishResult(resultId, note) {
  const response = await apiClient.post(
    `/results/${resultId}/publish`,
    note ? { note } : undefined,
  )
  return response.data
}

export async function fetchAssessmentComponents() {
  const response = await apiClient.get('/assessment-components')
  return response.data
}

export async function createAssessmentComponent(payload) {
  const response = await apiClient.post('/assessment-components', payload)
  return response.data
}

export async function updateAssessmentComponent(componentId, payload) {
  const response = await apiClient.patch(`/assessment-components/${componentId}`, payload)
  return response.data
}

export async function fetchGradingScales() {
  const response = await apiClient.get('/grading-scales')
  return response.data
}

export async function createGradingScale(payload) {
  const response = await apiClient.post('/grading-scales', payload)
  return response.data
}

export async function createGradeBand(gradingScaleId, payload) {
  const response = await apiClient.post(`/grading-scales/${gradingScaleId}/bands`, payload)
  return response.data
}

export async function fetchAssessmentConfigs() {
  const response = await apiClient.get('/assessment-configs')
  return response.data
}

export async function createAssessmentConfig(payload) {
  const response = await apiClient.post('/assessment-configs', payload)
  return response.data
}

export async function updateAssessmentConfig(configId, payload) {
  const response = await apiClient.patch(`/assessment-configs/${configId}`, payload)
  return response.data
}

export async function fetchRemarkOptions() {
  const response = await apiClient.get('/remark-options')
  return response.data
}

export async function saveFormMasterRemark(payload) {
  const response = await apiClient.post('/remarks/form-master', payload)
  return response.data
}

export async function savePrincipalRemark(payload) {
  const response = await apiClient.post('/remarks/principal', payload)
  return response.data
}

export async function savePromotionDecision(payload) {
  const response = await apiClient.post('/remarks/promotion', payload)
  return response.data
}
