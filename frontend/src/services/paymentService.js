import { apiClient } from './apiClient'

function extractFilename(disposition, fallback) {
  if (!disposition) return fallback
  const match = /filename="([^"]+)"/i.exec(disposition)
  return match ? match[1] : fallback
}

export async function fetchPayments(params = {}) {
  const response = await apiClient.get('/payments', { params })
  return response.data
}

export async function createPayment(payload) {
  const response = await apiClient.post('/payments', payload)
  return response.data
}

export async function downloadPaymentReceipt(paymentId) {
  const response = await apiClient.get(`/payments/${paymentId}/receipt`, { responseType: 'blob' })
  return {
    blob: response.data,
    filename: extractFilename(response.headers['content-disposition'], 'receipt.pdf'),
  }
}
