import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ReportsPage } from './ReportsPage'
import { useAuth } from '../hooks/useAuth'
import {
  fetchClassArms,
  fetchClassLevels,
  fetchSessions,
  fetchTerms,
} from '../services/academicService'
import { fetchEnrollments } from '../services/studentService'
import {
  fetchRemarkOptions,
  saveFormMasterRemark,
  savePrincipalRemark,
  savePromotionDecision,
} from '../services/resultService'
import { fetchReportHistory, generateClassReport } from '../services/reportService'
import { fetchClassTeacherAssignments } from '../services/classTeacherAssignmentService'
import { fetchMyTeacherProfile } from '../services/teacherService'


vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  fetchTerms: vi.fn(),
  fetchClassLevels: vi.fn(),
  fetchClassArms: vi.fn(),
}))
vi.mock('../services/studentService', () => ({ fetchEnrollments: vi.fn() }))
vi.mock('../services/classTeacherAssignmentService', () => ({ fetchClassTeacherAssignments: vi.fn() }))
vi.mock('../services/teacherService', () => ({ fetchMyTeacherProfile: vi.fn() }))
vi.mock('../services/resultService', () => ({
  fetchRemarkOptions: vi.fn(),
  saveFormMasterRemark: vi.fn(),
  savePrincipalRemark: vi.fn(),
  savePromotionDecision: vi.fn(),
}))
vi.mock('../services/reportService', () => ({
  fetchReportHistory: vi.fn(),
  generateStudentReport: vi.fn(),
  generateClassReport: vi.fn(),
  previewReport: vi.fn(),
  downloadReport: vi.fn(),
}))

const session = { id: 'ses1', name: '2025/2026' }
const term = { id: 't1', session_id: 'ses1', name: 'first' }
const level = { id: 'lvl1', name: 'JSS 1' }
const arm = { id: 'arm1', class_level_id: 'lvl1', name: 'A' }
const enrollment = {
  id: 'en1',
  class_arm_id: 'arm1',
  student: { first_name: 'Ada', last_name: 'Lovelace' },
  session: { id: 'ses1', name: '2025/2026' },
  class_arm: { id: 'arm1', name: 'A', class_level: { name: 'JSS 1' } },
}
const report = {
  id: 'rep1',
  report_type: 'student',
  filename: 'report-a1-first.pdf',
  student_count: 1,
  created_at: '2026-01-02T10:00:00Z',
}

describe('ReportsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchSessions.mockResolvedValue([session])
    fetchTerms.mockResolvedValue([term])
    fetchClassLevels.mockResolvedValue([level])
    fetchClassArms.mockResolvedValue([arm])
    fetchEnrollments.mockResolvedValue([enrollment])
    fetchReportHistory.mockResolvedValue([report])
    fetchRemarkOptions.mockResolvedValue({
      form_master: ['An excellent and hardworking student.'],
      principal: { A: 'Exceptional achievement. Congratulations!' },
      head_teacher: { A: "Head Teacher's remark for A." },
    })
    saveFormMasterRemark.mockResolvedValue([{ id: 'outcome1' }])
    savePrincipalRemark.mockResolvedValue([{ id: 'outcome1' }])
    savePromotionDecision.mockResolvedValue([{ id: 'outcome1' }])
    fetchMyTeacherProfile.mockResolvedValue({ id: 't1' })
    fetchClassTeacherAssignments.mockResolvedValue([
      { id: 'cta1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', is_active: true },
    ])
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><ReportsPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders report generation forms and history', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><ReportsPage /></MemoryRouter>)

    expect(await screen.findByText(/report-a1-first\.pdf/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /generate & download/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /generate class reports/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /preview/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^download$/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/^enrollment$/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/class arm/i)).toBeInTheDocument()
  })

  it('saves principal remarks and promotion decisions for admins', async () => {
    const user = userEvent.setup()
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><ReportsPage /></MemoryRouter>)

    expect(await screen.findByRole('heading', { name: /principal remark and promotion/i })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /^form master remark$/i })).not.toBeInTheDocument()

    await user.selectOptions(
      screen.getByLabelText(/predefined principal remark/i),
      'Exceptional achievement. Congratulations!',
    )
    await user.selectOptions(screen.getByLabelText(/promotion status/i), 'promoted')
    await user.click(screen.getByRole('button', { name: /save principal remark/i }))

    await waitFor(() => expect(savePrincipalRemark).toHaveBeenCalledTimes(1))
    expect(savePrincipalRemark).toHaveBeenCalledWith({
      remark: 'Exceptional achievement. Congratulations!',
      promotion_status: 'promoted',
      enrollment_ids: ['en1'],
    })

    await user.click(screen.getByRole('button', { name: /save promotion decision/i }))
    await waitFor(() => expect(savePromotionDecision).toHaveBeenCalledTimes(1))
    expect(savePromotionDecision).toHaveBeenCalledWith({
      promotion_status: 'promoted',
      enrollment_ids: ['en1'],
    })
  })

  it('requires explicit review before a Form Master saves a remark', async () => {
    const user = userEvent.setup()
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><ReportsPage /></MemoryRouter>)

    expect(await screen.findByRole('heading', { name: /^form master remark$/i })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /principal remark and promotion/i })).not.toBeInTheDocument()

    const saveButton = screen.getByRole('button', { name: /save form master remark/i })
    expect(saveButton).toBeDisabled()
    await user.selectOptions(
      screen.getByLabelText(/predefined remark/i),
      'An excellent and hardworking student.',
    )
    await user.click(screen.getByRole('checkbox', { name: /i have reviewed/i }))
    await user.click(saveButton)

    await waitFor(() => expect(saveFormMasterRemark).toHaveBeenCalledTimes(1))
    expect(saveFormMasterRemark).toHaveBeenCalledWith({
      remark: 'An excellent and hardworking student.',
      reviewed: true,
      enrollment_ids: ['en1'],
    })
  })

  it('shows the server reason when class report generation fails', async () => {
    const user = userEvent.setup()
    generateClassReport.mockRejectedValueOnce({
      response: { data: { detail: 'All results must be published before a report can be generated.' } },
    })
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><ReportsPage /></MemoryRouter>)

    await user.click(await screen.findByRole('button', { name: /generate class reports/i }))

    expect(
      await screen.findByText(/all results must be published before a report can be generated/i),
    ).toBeInTheDocument()
    expect(screen.queryByText(/api could not be reached/i)).not.toBeInTheDocument()
  })
})
