import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ResultsPage } from './ResultsPage'
import { useAuth } from '../hooks/useAuth'
import {
  fetchClassArms,
  fetchClassLevels,
  fetchSessions,
  fetchSubjects,
  fetchTerms,
} from '../services/academicService'
import { fetchEnrollments } from '../services/studentService'
import {
  approveResult,
  calculateResults,
  fetchAssessmentComponents,
  fetchGradingScales,
  fetchResults,
  publishResult,
} from '../services/resultService'
import { fetchClassTeacherAssignments } from '../services/classTeacherAssignmentService'
import { fetchSubjectAssignments } from '../services/subjectAssignmentService'
import { fetchMyTeacherProfile } from '../services/teacherService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  fetchTerms: vi.fn(),
  fetchClassLevels: vi.fn(),
  fetchClassArms: vi.fn(),
  fetchSubjects: vi.fn(),
}))
vi.mock('../services/studentService', () => ({ fetchEnrollments: vi.fn() }))
vi.mock('../services/resultService', () => ({
  fetchResults: vi.fn(),
  createResult: vi.fn(),
  updateResult: vi.fn(),
  calculateResults: vi.fn(),
  submitResult: vi.fn(),
  verifyResult: vi.fn(),
  approveResult: vi.fn(),
  publishResult: vi.fn(),
  fetchAssessmentComponents: vi.fn(),
  createAssessmentComponent: vi.fn(),
  updateAssessmentComponent: vi.fn(),
  fetchGradingScales: vi.fn(),
  createGradingScale: vi.fn(),
  createGradeBand: vi.fn(),
}))
vi.mock('../services/subjectAssignmentService', () => ({ fetchSubjectAssignments: vi.fn() }))
vi.mock('../services/classTeacherAssignmentService', () => ({ fetchClassTeacherAssignments: vi.fn() }))
vi.mock('../services/teacherService', () => ({ fetchMyTeacherProfile: vi.fn() }))

const component = {
  id: 'c1',
  name: 'Exam',
  code: 'EXAM',
  component_type: 'examination',
  max_score: '60.00',
  sort_order: 2,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const gradingScale = {
  id: 'gs1',
  name: 'Default grading scale',
  description: null,
  is_default: true,
  bands: [
    {
      id: 'gb1',
      grading_scale_id: 'gs1',
      grade: 'A',
      min_score: '80.00',
      max_score: '100.00',
      remark: 'Excellent',
      sort_order: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ],
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const result = {
  id: 'r1',
  enrollment_id: 'en1',
  term_id: 't1',
  subject_id: 'sub1',
  status: 'draft',
  total_score: null,
  grade: null,
  grade_remark: null,
  subject_position: null,
  computed_at: null,
  enrollment: {
    id: 'en1',
    student: { id: 's1', first_name: 'Ada', last_name: 'Lovelace', admission_number: 'A1' },
    session: { id: 'ses1', name: '2025/2026' },
    class_arm: { id: 'arm1', name: 'A', class_level: { id: 'lvl1', name: 'JSS 1' } },
  },
  term: { id: 't1', name: 'first', session_id: 'ses1' },
  subject: { id: 'sub1', name: 'Mathematics', code: 'MTH' },
  scores: [],
  status_history: [],
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const session = { id: 'ses1', name: '2025/2026', is_active: true }
const term = { id: 't1', session_id: 'ses1', name: 'first', is_active: true }
const level = { id: 'lvl1', name: 'JSS 1' }
const arm = { id: 'arm1', class_level_id: 'lvl1', name: 'A' }
const subject = { id: 'sub1', name: 'Mathematics', code: 'MTH', is_active: true }
const enrollment = {
  id: 'en1',
  student_id: 's1',
  session_id: 'ses1',
  class_arm_id: 'arm1',
  status: 'active',
  student: { first_name: 'Ada', last_name: 'Lovelace' },
  session: { id: 'ses1', name: '2025/2026' },
  class_arm: { id: 'arm1', name: 'A', class_level: { name: 'JSS 1' } },
}

describe('ResultsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchAssessmentComponents.mockResolvedValue([component])
    fetchGradingScales.mockResolvedValue([gradingScale])
    fetchResults.mockResolvedValue([result])
    fetchEnrollments.mockResolvedValue([enrollment])
    fetchSubjects.mockResolvedValue([subject])
    fetchSessions.mockResolvedValue([session])
    fetchTerms.mockResolvedValue([term])
    fetchClassLevels.mockResolvedValue([level])
    fetchClassArms.mockResolvedValue([arm])
    fetchMyTeacherProfile.mockResolvedValue(null)
    fetchSubjectAssignments.mockResolvedValue([])
    fetchClassTeacherAssignments.mockResolvedValue([])
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><ResultsPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders results read-only for users without write actions', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'accountant', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    expect(screen.getByText(/read-only view/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create component/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create result/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /run calculation/i })).not.toBeInTheDocument()
  })

  it('does not offer admins class calculation or score entry', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: /create component/i })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create result/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /run calculation/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^submit$/i })).not.toBeInTheDocument()
  })

  it('warns Form Masters when no grading scale is configured', async () => {
    fetchGradingScales.mockResolvedValue([])
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchMyTeacherProfile.mockResolvedValue({ id: 't1', first_name: 'John', last_name: 'Doe' })
    fetchSubjectAssignments.mockResolvedValue([
      { id: 'a1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', subject_id: 'sub1' },
    ])
    fetchClassTeacherAssignments.mockResolvedValue([
      { id: 'cta1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', is_active: true },
    ])
    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect(await screen.findByText(/no default grading scale with grade bands/i)).toBeInTheDocument()
    expect(screen.getByText(/no default grading scale with grade bands/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /run calculation/i })).toBeDisabled()
  })

  it('limits teacher result entry to assigned classes and subjects', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchMyTeacherProfile.mockResolvedValue({ id: 't1', first_name: 'John', last_name: 'Doe' })
    fetchSubjectAssignments.mockResolvedValue([
      { id: 'a1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', subject_id: 'sub1' },
    ])

    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: /create result/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /submit/i })).toBeInTheDocument()
    expect(screen.getByText(/assigned class\/subject combinations/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create component/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /run calculation/i })).not.toBeInTheDocument()
  })

  it('offers class calculation only to teachers with an active Form Master assignment', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchMyTeacherProfile.mockResolvedValue({ id: 't1', first_name: 'John', last_name: 'Doe' })
    fetchSubjectAssignments.mockResolvedValue([
      { id: 'a1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', subject_id: 'sub1' },
    ])
    fetchClassTeacherAssignments.mockResolvedValue([
      { id: 'cta1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', is_active: true },
      { id: 'cta2', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm2', is_active: false },
    ])

    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect(await screen.findByRole('button', { name: /run calculation/i })).toBeInTheDocument()
    expect(screen.getByText(/form-master view: you can run class calculations/i)).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: /class arm/i })).toHaveTextContent(/JSS 1 - A/i)
    expect(screen.queryByText(/JSS 1 - B/i)).not.toBeInTheDocument()
  })

  it('shows the server reason when a Form Master calculation fails', async () => {
    const user = userEvent.setup()
    calculateResults.mockRejectedValueOnce({
      response: { data: { detail: 'Result r1 is missing scores for: EXAM.' } },
    })
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchMyTeacherProfile.mockResolvedValue({ id: 't1', first_name: 'John', last_name: 'Doe' })
    fetchSubjectAssignments.mockResolvedValue([
      { id: 'a1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', subject_id: 'sub1' },
    ])
    fetchClassTeacherAssignments.mockResolvedValue([
      { id: 'cta1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', is_active: true },
    ])

    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    const calculateButton = await screen.findByRole('button', { name: /run calculation/i })
    const termSelect = screen.getAllByRole('combobox', { name: /^term$/i }).at(-1)
    const subjectSelect = screen.getAllByRole('combobox', { name: /^subject$/i }).at(-1)
    await user.selectOptions(termSelect, 't1')
    await user.selectOptions(screen.getByRole('combobox', { name: /class arm/i }), 'arm1')
    await user.selectOptions(subjectSelect, 'sub1')
    await user.click(calculateButton)

    await waitFor(() => expect(calculateResults).toHaveBeenCalledTimes(1))
    expect(await screen.findByText(/result r1 is missing scores for: exam/i)).toBeInTheDocument()
    expect(screen.queryByText(/api could not be reached/i)).not.toBeInTheDocument()
  })

  it('shows empty state for teachers without assignments', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchMyTeacherProfile.mockResolvedValue({ id: 't1', first_name: 'John', last_name: 'Doe' })
    fetchSubjectAssignments.mockResolvedValue([])

    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect(await screen.findByText(/no assigned subjects/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create result/i })).not.toBeInTheDocument()
  })

  it('disables teacher score entry when there is no active academic period', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchMyTeacherProfile.mockResolvedValue({ id: 't1', first_name: 'John', last_name: 'Doe' })
    fetchSubjectAssignments.mockResolvedValue([
      { id: 'a1', teacher_id: 't1', session_id: 'ses1', class_arm_id: 'arm1', subject_id: 'sub1' },
    ])
    fetchSessions.mockResolvedValue([{ ...session, is_active: false }])

    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect(await screen.findByText(/no active academic session or term/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create result/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: /^term$/i })).not.toBeInTheDocument()
    expect(screen.queryByText('Academic period')).not.toBeInTheDocument()
  })

  it('offers admins approval and publication when the school has no principal', async () => {
    const user = userEvent.setup()
    const verifiedResult = { ...result, status: 'verified' }
    const approvedResult = { ...result, status: 'approved' }
    fetchResults.mockResolvedValueOnce([verifiedResult]).mockResolvedValue([approvedResult])
    approveResult.mockResolvedValue(approvedResult)
    publishResult.mockResolvedValue({ ...result, status: 'published' })
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' }, has_principal: false },
    })

    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    await user.click(screen.getByRole('button', { name: /approve/i }))
    await waitFor(() => expect(approveResult).toHaveBeenCalledWith('r1'))

    await user.click(await screen.findByRole('button', { name: /publish/i }))
    await waitFor(() => expect(publishResult).toHaveBeenCalledWith('r1'))
  })

  it('does not offer admins approval when an active principal exists', async () => {
    fetchResults.mockResolvedValue([{ ...result, status: 'verified' }])
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' }, has_principal: true },
    })

    render(<MemoryRouter><ResultsPage /></MemoryRouter>)

    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: /approve/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /publish/i })).not.toBeInTheDocument()
  })
})
