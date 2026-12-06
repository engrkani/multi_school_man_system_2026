import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AttendancePage } from './AttendancePage'
import { useAuth } from '../hooks/useAuth'
import {
  fetchClassArms,
  fetchClassLevels,
  fetchSessions,
  fetchTerms,
} from '../services/academicService'
import { fetchEnrollments } from '../services/studentService'
import { fetchAttendanceRecords, fetchAttendanceSummary } from '../services/attendanceService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  fetchTerms: vi.fn(),
  fetchClassLevels: vi.fn(),
  fetchClassArms: vi.fn(),
}))
vi.mock('../services/studentService', () => ({ fetchEnrollments: vi.fn() }))
vi.mock('../services/attendanceService', () => ({
  fetchAttendanceRecords: vi.fn(),
  fetchAttendanceSummary: vi.fn(),
  createAttendanceRecord: vi.fn(),
  updateAttendanceRecord: vi.fn(),
}))

const session = { id: 'ses1', name: '2025/2026' }
const term = { id: 't1', session_id: 'ses1', name: 'first' }
const level = { id: 'lvl1', name: 'JSS 1' }
const arm = { id: 'arm1', class_level_id: 'lvl1', name: 'A' }
const enrollment = {
  id: 'en1',
  student: { first_name: 'Ada', last_name: 'Lovelace', admission_number: 'A1' },
  session: { id: 'ses1', name: '2025/2026' },
  class_arm: { id: 'arm1', name: 'A', class_level: { name: 'JSS 1' } },
}
const record = {
  id: 'r1',
  enrollment_id: 'en1',
  term_id: 't1',
  attendance_date: '2026-01-10',
  status: 'present',
  notes: null,
  enrollment: { student: { first_name: 'Ada', last_name: 'Lovelace' }, class_arm_id: 'arm1' },
  term: { id: 't1', name: 'first' },
}
const summary = { total_records: 1, present: 1, absent: 0, late: 0, excused: 0, attendance_rate: '100.00' }

describe('AttendancePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchSessions.mockResolvedValue([session])
    fetchTerms.mockResolvedValue([term])
    fetchClassLevels.mockResolvedValue([level])
    fetchClassArms.mockResolvedValue([arm])
    fetchEnrollments.mockResolvedValue([enrollment])
    fetchAttendanceRecords.mockResolvedValue([record])
    fetchAttendanceSummary.mockResolvedValue(summary)
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><AttendancePage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders records and summary read-only for users without write access', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'principal', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><AttendancePage /></MemoryRouter>)

    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    expect(screen.getByText(/100\.00%/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^record$/i })).not.toBeInTheDocument()
    expect(screen.getByText(/read-only/i)).toBeInTheDocument()
  })

  it('shows recording form for write roles', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><AttendancePage /></MemoryRouter>)

    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: /^record$/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/enrollment/i)).toBeInTheDocument()
  })
})
