import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from './apiClient'
import {
  createAssessmentConfig,
  fetchAssessmentConfigs,
  fetchRemarkOptions,
  saveFormMasterRemark,
  savePrincipalRemark,
  savePromotionDecision,
  updateAssessmentConfig,
} from './resultService'
import { extractFilename, generateClassReport, generateStudentReport } from './reportService'
import { fetchReportVerification } from './reportVerificationService'
import { deleteSubjectAssignment } from './subjectAssignmentService'

vi.mock('./apiClient', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}))

describe('assessment config and remark service wrappers', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    apiClient.get.mockResolvedValue({ data: [{ id: 'cfg1' }] })
    apiClient.post.mockResolvedValue({ data: { id: 'created' } })
    apiClient.patch.mockResolvedValue({ data: { id: 'updated' } })
  })

  it('calls assessment config endpoints with the expected payloads', async () => {
    const payload = { name: 'Primary settings' }
    await expect(fetchAssessmentConfigs()).resolves.toEqual([{ id: 'cfg1' }])
    await expect(createAssessmentConfig(payload)).resolves.toEqual({ id: 'created' })
    await expect(updateAssessmentConfig('cfg1', payload)).resolves.toEqual({ id: 'updated' })

    expect(apiClient.get).toHaveBeenCalledWith('/assessment-configs')
    expect(apiClient.post).toHaveBeenCalledWith('/assessment-configs', payload)
    expect(apiClient.patch).toHaveBeenCalledWith('/assessment-configs/cfg1', payload)
  })

  it('calls remark option and remark save endpoints', async () => {
    const enrollmentIds = ['en1', 'en2']
    await fetchRemarkOptions()
    await saveFormMasterRemark({ remark: 'Well done', reviewed: true, enrollment_ids: enrollmentIds })
    await savePrincipalRemark({ remark: 'Keep going', enrollment_ids: enrollmentIds })
    await savePromotionDecision({ promotion_status: 'promoted', enrollment_ids: enrollmentIds })

    expect(apiClient.get).toHaveBeenCalledWith('/remark-options')
    expect(apiClient.post).toHaveBeenCalledWith('/remarks/form-master', {
      remark: 'Well done',
      reviewed: true,
      enrollment_ids: enrollmentIds,
    })
    expect(apiClient.post).toHaveBeenCalledWith('/remarks/principal', {
      remark: 'Keep going',
      enrollment_ids: enrollmentIds,
    })
    expect(apiClient.post).toHaveBeenCalledWith('/remarks/promotion', {
      promotion_status: 'promoted',
      enrollment_ids: enrollmentIds,
    })
  })
})

describe('report verification service', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('calls the public endpoint with an encoded opaque reference', async () => {
    apiClient.get.mockResolvedValueOnce({ data: { school_name: 'Alpha Secondary School' } })

    await expect(fetchReportVerification('a/b?c')).resolves.toEqual({
      school_name: 'Alpha Secondary School',
    })
    expect(apiClient.get).toHaveBeenCalledWith('/report-verification/a%2Fb%3Fc', {
      skipTenantHeader: true,
    })
  })
})

function pdfResponse(filename = 'report.pdf') {
  return {
    status: 200,
    data: new Blob(['%PDF-1.4 mock report'], { type: 'application/pdf' }),
    headers: {
      'content-type': 'application/pdf',
      'content-disposition': `attachment; filename="${filename}"`,
    },
  }
}

describe('report service payload mapping', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    apiClient.get.mockResolvedValue(pdfResponse())
  })

  it('maps snake_case form values to report query parameters', async () => {
    await generateStudentReport({ enrollment_id: 'en1', term_id: 't1' })
    await generateClassReport({ term_id: 't1', class_arm_id: 'arm1' })

    expect(apiClient.get).toHaveBeenCalledWith('/reports/student', {
      params: { enrollment_id: 'en1', term_id: 't1' },
      responseType: 'blob',
      timeout: 30000,
    })
    expect(apiClient.get).toHaveBeenCalledWith('/reports/class', {
      params: { term_id: 't1', class_arm_id: 'arm1' },
      responseType: 'blob',
      timeout: 30000,
    })
  })

  it('returns PDF bytes and the server filename', async () => {
    apiClient.get.mockResolvedValueOnce(pdfResponse('class-report-first.pdf'))
    const doc = await generateClassReport({ term_id: 't1', class_arm_id: 'arm1' })

    expect(doc.filename).toBe('class-report-first.pdf')
    expect(await doc.blob.text()).toContain('%PDF-1.4')
  })

  it('rejects non-PDF responses with the server detail', async () => {
    apiClient.get.mockResolvedValueOnce({
      status: 409,
      data: new Blob([JSON.stringify({ detail: 'All results must be published before a report can be generated.' })], {
        type: 'application/json',
      }),
      headers: { 'content-type': 'application/json' },
    })

    await expect(generateStudentReport({ enrollment_id: 'en1', term_id: 't1' })).rejects.toMatchObject({
      response: {
        status: 409,
        data: { detail: 'All results must be published before a report can be generated.' },
      },
    })
  })

  it('reads RFC 5987 filenames', () => {
    expect(extractFilename("attachment; filename*=UTF-8''class%20report%20first.pdf", 'report.pdf')).toBe(
      'class report first.pdf',
    )
  })
})

describe('subject assignment removal wrapper', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    apiClient.delete.mockResolvedValue({ status: 204 })
  })

  it('calls the delete endpoint for the selected assignment', async () => {
    await expect(deleteSubjectAssignment('a1')).resolves.toBeUndefined()
    expect(apiClient.delete).toHaveBeenCalledWith('/subject-assignments/a1')
  })
})
