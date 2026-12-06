import { apiClient } from './apiClient'

const PDF_TIMEOUT = 30000

export function extractFilename(disposition, fallback) {
  if (!disposition) return fallback

  const encodedMatch = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (encodedMatch) {
    const value = encodedMatch[1].trim().replace(/^["']|["']$/g, '')
    try {
      return decodeURIComponent(value)
    } catch {
      return value || fallback
    }
  }

  const match = /filename="?([^";]+)"?/i.exec(disposition)
  return match ? match[1].trim() : fallback
}

function getHeader(headers, name) {
  if (!headers) return ''
  if (typeof headers.get === 'function') return headers.get(name) || ''
  return headers[name] || ''
}

async function blobToText(blob) {
  if (!blob) return ''
  if (typeof blob === 'string') return blob
  if (typeof blob.text === 'function') return blob.text()
  if (typeof blob.arrayBuffer === 'function') {
    return new TextDecoder().decode(await blob.arrayBuffer())
  }
  return ''
}

function detailFromText(text) {
  const value = String(text || '').trim()
  if (!value) return ''

  try {
    const parsed = JSON.parse(value)
    if (typeof parsed.detail === 'string') return parsed.detail
    if (Array.isArray(parsed.detail) && parsed.detail[0]?.msg) return parsed.detail[0].msg
    if (typeof parsed.message === 'string') return parsed.message
  } catch {
    return value
  }

  return value
}

function responseError(response, detail) {
  const error = new Error(detail)
  error.response = { status: response?.status, data: { detail } }
  return error
}

async function readPdf(response, fallbackFilename) {
  const blob = response.data
  const contentType = String(getHeader(response.headers, 'content-type') || blob?.type || '').toLowerCase()
  const signature = await blobToText(blob?.slice ? blob.slice(0, 5) : null)

  if (!contentType.includes('application/pdf') || !signature.startsWith('%PDF-')) {
    const detail = detailFromText(await blobToText(blob))
    throw responseError(response, detail || 'The report could not be generated.')
  }

  return {
    blob,
    filename: extractFilename(getHeader(response.headers, 'content-disposition'), fallbackFilename),
  }
}

export async function fetchReportHistory(params = {}) {
  const response = await apiClient.get('/reports/history', { params })
  return response.data
}

export async function generateStudentReport({ enrollment_id, term_id, enrollmentId = enrollment_id, termId = term_id } = {}) {
  const response = await apiClient.get('/reports/student', {
    params: { enrollment_id: enrollmentId, term_id: termId },
    responseType: 'blob',
    timeout: PDF_TIMEOUT,
  })

  return readPdf(response, 'student-report.pdf')
}

export async function generateClassReport({ term_id, class_arm_id, termId = term_id, classArmId = class_arm_id } = {}) {
  const response = await apiClient.get('/reports/class', {
    params: { term_id: termId, class_arm_id: classArmId },
    responseType: 'blob',
    timeout: PDF_TIMEOUT,
  })

  return readPdf(response, 'class-report.pdf')
}

export async function previewReport(reportId) {
  const response = await apiClient.get(`/reports/${reportId}/preview`, {
    responseType: 'blob',
    timeout: PDF_TIMEOUT,
  })
  return readPdf(response, 'report.pdf')
}

export async function downloadReport(reportId) {
  const response = await apiClient.get(`/reports/${reportId}/download`, {
    responseType: 'blob',
    timeout: PDF_TIMEOUT,
  })
  return readPdf(response, 'report.pdf')
}
