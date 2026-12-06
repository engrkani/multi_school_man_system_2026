import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { TeacherHomePage } from './TeacherHomePage'
import { useAuth } from '../hooks/useAuth'
import { fetchSessions, fetchTerms } from '../services/academicService'
import { fetchClassTeacherAssignments } from '../services/classTeacherAssignmentService'
import { fetchEnrollments } from '../services/studentService'
import { fetchResults } from '../services/resultService'
import { fetchSubjectAssignments } from '../services/subjectAssignmentService'
import { fetchMyTeacherProfile } from '../services/teacherService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/academicService', () => ({ fetchSessions: vi.fn(), fetchTerms: vi.fn() }))
vi.mock('../services/classTeacherAssignmentService', () => ({ fetchClassTeacherAssignments: vi.fn() }))
vi.mock('../services/studentService', () => ({ fetchEnrollments: vi.fn() }))
vi.mock('../services/resultService', () => ({ fetchResults: vi.fn() }))
vi.mock('../services/subjectAssignmentService', () => ({ fetchSubjectAssignments: vi.fn() }))
vi.mock('../services/teacherService', () => ({ fetchMyTeacherProfile: vi.fn() }))

const profile = {
  id: 't1',
  first_name: 'Tunde',
  last_name: 'Teacher',
  staff_number: 'STF-001',
  is_active: true,
  linked_account: { email: 'teacher@alpha.example.com' },
}
const session = { id: 'ses1', name: '2026/2027', is_active: true }
const term = { id: 'term1', session_id: 'ses1', name: 'First term', is_active: true }
const assignment = {
  id: 'a1',
  teacher_id: 't1',
  session_id: 'ses1',
  class_arm_id: 'arm1',
  subject_id: 'sub1',
  session,
  class_arm: { id: 'arm1', name: 'A', class_level: { name: 'Primary 1' } },
  subject: { id: 'sub1', name: 'Mathematics', code: 'MTH' },
}
const enrollment = {
  id: 'en1',
  session_id: 'ses1',
  class_arm_id: 'arm1',
  status: 'active',
  student: { first_name: 'Ada', last_name: 'Lovelace' },
}
const result = {
  id: 'r1',
  term_id: 'term1',
  subject_id: 'sub1',
  enrollment: { session_id: 'ses1', class_arm_id: 'arm1' },
}

describe('TeacherHomePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1', name: 'Alpha' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
      signOut: vi.fn(),
    })
    fetchMyTeacherProfile.mockResolvedValue(profile)
    fetchSubjectAssignments.mockResolvedValue([assignment])
    fetchClassTeacherAssignments.mockResolvedValue([])
    fetchSessions.mockResolvedValue([session])
    fetchTerms.mockResolvedValue([term])
    fetchEnrollments.mockResolvedValue([enrollment])
    fetchResults.mockResolvedValue([result])
  })

  it('shows the active period, assigned students, progress, and Record Scores action', async () => {
    render(<MemoryRouter><TeacherHomePage /></MemoryRouter>)

    expect(await screen.findByText(/2026\/2027 · First term/)).toBeInTheDocument()
    expect(screen.getAllByText('1').length).toBeGreaterThan(0)
    expect(screen.getByText('100%')).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: /record scores/i })[0]).toHaveAttribute('href', '/modules/results')
    expect(screen.getByRole('option', { name: 'Mathematics' })).toBeInTheDocument()
  })

  it('warns teachers when no active academic period is configured', async () => {
    fetchSessions.mockResolvedValue([{ ...session, is_active: false }])
    fetchTerms.mockResolvedValue([])

    render(<MemoryRouter><TeacherHomePage /></MemoryRouter>)

    expect(await screen.findByText(/no active academic session or term/i)).toBeInTheDocument()
    expect(screen.getByText('0%')).toBeInTheDocument()
  })
})
